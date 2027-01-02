import type { CastRequest } from "../features/play/MagicDialog";
import type { MarketView } from "../features/play/MarketDialog";
import { isAutomaticRoll, rollSummary } from "../lib/dice";
import type { HealOption } from "../features/play/PatchUp";
import type { NightTally } from "../features/play/NightDialog";
import type { ReviveOption } from "../components/ReviveOffer";
import type { PathCatalog, PathOption } from "../features/play/SubclassChoice";
import { useCallback, useEffect, useMemo, useReducer, useRef, useState } from "react";
import type { Sheet,  BastionView, Bench, BenchApi, BenchRequest,
  PlotPull,
  CampaignDetail,
  ChoiceUpdate,
  PendingRoll,
  RollResult,
  StoryHit,
  StreamDone,
  TypedStreamEvent,
  BonesTable, FeastView,
  ShipMove, CrimeMove, JourneyMove, HuntMove, RealmMove, WorldMove, NemesisMove
} from "../types";
import { ApiError, deleteJson, errorMessage, getJson, isAbortError, patchJson, postJson, streamRequest, uploadFile } from "../lib/api";
import { createIdempotencyKey } from "../lib/idempotency";
import {
  initialPlayState,
  playReducer,
  type RetryOperation
} from "../features/play/state";

const formatRollResult = rollSummary;

function temporaryPlayerTurn(campaignId: number, content: string) {
  return {
    id: -Date.now(),
    campaign_id: campaignId,
    speaker: "Player" as const,
    content,
    created_at: new Date().toISOString()
  };
}

export function useCampaignPlay(
  campaignId: number | null,
  onOperationSettled?: () => Promise<void> | void
) {
  const [detail, setDetail] = useState<CampaignDetail | null>(null);
  const [state, dispatch] = useReducer(playReducer, initialPlayState);
  const [mutationPending, setMutationPending] = useState<string | null>(null);
  const streamController = useRef<AbortController | null>(null);
  const operationVersion = useRef(0);
  const activeCampaign = useRef<number | null>(campaignId);

  const setAction = useCallback((value: string) => {
    dispatch({ type: "set_action", value });
    if (campaignId) {
      const key = `tavernlight.actionDraft.${campaignId}`;
      if (value) window.localStorage.setItem(key, value);
      else window.localStorage.removeItem(key);
    }
  }, [campaignId]);

  useEffect(() => {
    activeCampaign.current = campaignId;
  }, [campaignId]);

  const refreshDetail = useCallback(
    async (targetId = campaignId, signal?: AbortSignal) => {
      if (!targetId) {
        setDetail(null);
        return null;
      }
      const next = await getJson<CampaignDetail>(`/campaigns/${targetId}`, signal);
      if (activeCampaign.current !== targetId) return null;
      setDetail(next);
      const recovery = next.recoverable_operation;
      const retry: RetryOperation | null = recovery
        ? recovery.kind === "action"
          ? {
              kind: "action",
              campaignId: targetId,
              content: recovery.action_text,
              idempotencyKey: recovery.idempotency_key
            }
          : recovery.pending_roll
            ? {
                kind: "roll",
                campaignId: targetId,
                pendingRollId: recovery.pending_roll.id,
                idempotencyKey: recovery.idempotency_key
              }
            : null
        : next.opening.retryable
          ? {
              kind: "opening",
              campaignId: targetId,
              idempotencyKey: next.opening.idempotency_key ?? createIdempotencyKey()
            }
          : null;
      dispatch({
        type: "loaded",
        choices: next.choices,
        pendingRoll: next.pending_roll ?? recovery?.pending_roll ?? null,
        retry,
        error: recovery?.error ?? null,
        rollResult: recovery?.dice_roll
          ? formatRollResult(recovery.dice_roll)
          : next.last_roll
            ? formatRollResult(next.last_roll)
            : "No rolls yet"
      });
      return next;
    },
    [campaignId]
  );

  useEffect(() => {
    const previous = streamController.current;
    streamController.current = null;
    previous?.abort();
    operationVersion.current += 1;
    setMutationPending(null);
    const draft = campaignId ? window.localStorage.getItem(`tavernlight.actionDraft.${campaignId}`) ?? "" : "";
    dispatch({ type: "reset", hasCampaign: campaignId !== null, draft });
    setDetail(null);
    if (!campaignId) return;
    const controller = new AbortController();
    refreshDetail(campaignId, controller.signal).catch((error: unknown) => {
      if (!isAbortError(error) && activeCampaign.current === campaignId) {
        dispatch({ type: "load_failed", message: errorMessage(error) });
      }
    });
    return () => { controller.abort(); streamController.current?.abort(); };
  }, [campaignId, refreshDetail]);

  const applyChoiceUpdate = useCallback((update: ChoiceUpdate) => {
    dispatch({ type: "choices", choices: update.choices });
    setDetail((current) =>
      current
        ? {
            ...current,
            choices: update.choices,
            world_state: {
              ...current.world_state,
              current_location: update.location,
              active_objective: update.objective,
              scene_summary: update.summary,
              choices_json: JSON.stringify(update.choices)
            }
          }
        : current
    );
  }, []);

  const handleEvent = useCallback(
    (event: TypedStreamEvent, targetCampaignId: number) => {
      if (activeCampaign.current !== targetCampaignId) return;
      switch (event.name) {
        case "phase": {
          const phase = event.envelope.data.status;
          if (phase === "checking_action") {
            dispatch({ type: "phase", phase: "checking", message: "Checking the action..." });
          } else if (phase === "dm_streaming") {
            dispatch({ type: "phase", phase: "generating", message: "The DM is shaping the scene..." });
          } else {
            dispatch({
              type: "phase",
              phase: "checking",
              message: "Preparing the next scene state and choices..."
            });
          }
          break;
        }
        case "narration":
        case "narration_delta":
          dispatch({ type: "append_draft", content: event.envelope.data.content });
          break;
        case "narration_replace":
          dispatch({ type: "replace_draft", content: event.envelope.data.content });
          break;
        case "roll_required":
          dispatch({ type: "roll_required", pendingRoll: event.envelope.data });
          break;
        case "roll_result":
          dispatch({ type: "roll_result", text: formatRollResult(event.envelope.data), roll: event.envelope.data });
          break;
        case "choices_updated":
          applyChoiceUpdate(event.envelope.data);
          break;
        case "encounter_started":
        case "encounter_updated":
          setDetail((current) => current ? { ...current, encounter: event.envelope.data } : current);
          break;
        case "combat_log":
          dispatch({ type: "phase", phase: "generating", message: event.envelope.data.events.join(" ") });
          break;
        case "party_recovered":
          dispatch({ type: "phase", phase: "ready", message: event.envelope.data.message });
          break;
        case "error":
          const error = event.envelope.data;
          dispatch({
            type: "operation_error",
            message: error.detail ? `${error.message} ${error.detail}` : error.message,
            retryable: error.retryable
          });
          break;
        case "stream_started":
        case "replay":
        case "done":
          break;
      }
    },
    [applyChoiceUpdate]
  );

  const runOperation = useCallback(
    async (operation: RetryOperation, optimistic: boolean) => {
      const targetId = operation.campaignId;
      if (activeCampaign.current !== targetId || streamController.current) return;
      const controller = new AbortController();
      streamController.current = controller;
      const version = ++operationVersion.current;
      dispatch({ type: "operation_started", operation });
      if (optimistic && operation.kind === "action") {
        window.localStorage.removeItem(`tavernlight.actionDraft.${targetId}`);
        setDetail((current) =>
          current
            ? {
                ...current,
                turns: [...current.turns, temporaryPlayerTurn(targetId, operation.content)]
              }
            : current
        );
      }

      const completion: { status?: StreamDone["status"] } = {};
      let pendingText = "";
      let frame = 0;
      function flushText() {
        window.cancelAnimationFrame(frame);
        frame = 0;
        if (pendingText && version === operationVersion.current && activeCampaign.current === targetId) {
          dispatch({ type: "append_draft", content: pendingText });
        }
        pendingText = "";
      }
      try {
        const path = operation.kind === "action"
          ? `/campaigns/${targetId}/actions/stream`
          : operation.kind === "opening"
            ? `/campaigns/${targetId}/opening/stream`
          : operation.kind === "roll"
            ? `/campaigns/${targetId}/rolls/${operation.pendingRollId}/resolve/stream`
            : `/campaigns/${targetId}/encounters/${operation.encounterId}/actions/stream`;
        const body = operation.kind === "action"
          ? { content: operation.content }
          : operation.kind === "combat"
            ? { action_id: operation.actionId, target_id: operation.targetId, destination_lane: operation.destinationLane,
                ...(operation.slotLevel ? { slot_level: operation.slotLevel } : {}),
                ...(operation.also ? { also: operation.also } : {}),
                ...(operation.words ? { words: operation.words } : {}) }
            : operation.kind === "roll" && (operation.useInspiration || operation.manualRolls || operation.portent)
              ? {
                  ...(operation.useInspiration ? { use_inspiration: true } : {}),
                  ...(operation.manualRolls ? { manual_rolls: operation.manualRolls } : {}),
                  ...(operation.portent ? { portent: operation.portent } : {})
                }
              : undefined;
        await streamRequest({
          path,
          body,
          idempotencyKey: operation.idempotencyKey,
          signal: controller.signal,
          expectedCampaignId: targetId,
          onEvent: (event) => {
            if (version !== operationVersion.current || activeCampaign.current !== targetId) return;
            if (event.name === "narration_delta") {
              pendingText += event.envelope.data.content;
              if (!frame) frame = window.requestAnimationFrame(flushText);
              return;
            }
            flushText();
            handleEvent(event, targetId);
            if (event.name === "done") completion.status = event.envelope.data.status;
          }
        });
        if (version !== operationVersion.current || activeCampaign.current !== targetId) return;
        if (!completion.status) {
          throw new Error("The server stream ended without a completion state.");
        }
        try {
          await refreshDetail(targetId, controller.signal);
        } catch {
          if (version === operationVersion.current) {
            dispatch({ type: "operation_done", status: completion.status });
            dispatch({ type: "operation_error", message: "Could not refresh the saved scene. Reload this campaign to continue.", retryable: false });
          }
          return;
        }
        if (version !== operationVersion.current || activeCampaign.current !== targetId) return;
        dispatch({ type: "operation_done", status: completion.status });
        void Promise.resolve(onOperationSettled?.()).catch(() => {});
      } catch (error: unknown) {
        if (version !== operationVersion.current || activeCampaign.current !== targetId) return;
        if (isAbortError(error)) {
          dispatch({ type: "cancelled" });
          return;
        }
        const retryable = error instanceof ApiError ? error.retryable : true;
        if (!retryable) {
          try { await refreshDetail(targetId, controller.signal); } catch { /* Keep the request error. */ }
          if (version !== operationVersion.current || activeCampaign.current !== targetId) return;
          if (optimistic && operation.kind === "action") {
            dispatch({ type: "set_action", value: operation.content });
            window.localStorage.setItem(`tavernlight.actionDraft.${targetId}`, operation.content);
          }
        }
        dispatch({ type: "operation_error", message: errorMessage(error), retryable });
        dispatch({ type: "operation_done", status: "failed" });
      } finally {
        window.cancelAnimationFrame(frame);
        if (streamController.current === controller) streamController.current = null;
      }
    },
    [handleEvent, onOperationSettled, refreshDetail]
  );

  const submitAction = useCallback(
    async (content: string) => {
      if (!campaignId || !content.trim() || state.streaming || state.pendingRoll || state.retry) return;
      await runOperation(
        {
          kind: "action",
          campaignId,
          content: content.trim(),
          idempotencyKey: createIdempotencyKey()
        },
        true
      );
    },
    [campaignId, runOperation, state.pendingRoll, state.retry, state.streaming]
  );

  const generateOpening = useCallback(async (targetId = campaignId) => {
    if (!targetId || state.streaming) return;
    const existing = detail?.campaign.id === targetId ? detail.opening.idempotency_key : null;
    await runOperation(
      {
        kind: "opening",
        campaignId: targetId,
        idempotencyKey: existing ?? createIdempotencyKey()
      },
      false
    );
  }, [campaignId, detail, runOperation, state.streaming]);

  const resolvePendingRoll = useCallback(async (useInspiration = false, manualRolls?: number[], portent?: number) => {
    if (!campaignId || !state.pendingRoll || state.streaming) return;
    if (state.retry?.kind === "roll" && state.retry.pendingRollId === state.pendingRoll.id) {
      await runOperation(state.retry, false);
      return;
    }
    await runOperation(
      {
        kind: "roll",
        campaignId,
        pendingRollId: state.pendingRoll.id,
        idempotencyKey: createIdempotencyKey(),
        useInspiration,
        ...(manualRolls ? { manualRolls } : {}),
        ...(portent ? { portent } : {})
      },
      false
    );
  }, [campaignId, runOperation, state.pendingRoll, state.retry, state.streaming]);

  // A fight action whose die has nothing to beat (Dodge, Rage, Bless) resolves without asking.
  const autoRolled = useRef<number | null>(null);
  useEffect(() => {
    const pending = state.pendingRoll;
    if (!pending || state.streaming || state.retry || autoRolled.current === pending.id) return;
    if (!isAutomaticRoll(pending)) return;
    autoRolled.current = pending.id;
    void resolvePendingRoll();
  }, [resolvePendingRoll, state.pendingRoll, state.retry, state.streaming]);

  const submitCombatAction = useCallback(async (
    encounterId: number,
    actionId: string,
    targetId: number | null,
    destinationLane: "front" | "back" | null = null,
    slotLevel: number | null = null,
    also: string | null = null,
    words = ""
  ) => {
    if (!campaignId || state.streaming || state.pendingRoll || state.retry) return;
    await runOperation({ kind: "combat", campaignId, encounterId, actionId, targetId,
      destinationLane, slotLevel, also, words, idempotencyKey: createIdempotencyKey() }, false);
  }, [campaignId, runOperation, state.pendingRoll, state.retry, state.streaming]);

  const retry = useCallback(async () => {
    if (!state.retry || state.streaming || activeCampaign.current !== state.retry.campaignId) return;
    await runOperation(state.retry, false);
  }, [runOperation, state.retry, state.streaming]);

  const cancel = useCallback(() => {
    streamController.current?.abort();
  }, []);

  const loadOlderTurns = useCallback(async () => {
    if (!campaignId || mutationPending || !detail?.turn_page.has_more || !detail.turn_page.next_cursor) return;
    setMutationPending("history");
    try {
      const older = await getJson<CampaignDetail>(
        `/campaigns/${campaignId}?cursor=${encodeURIComponent(detail.turn_page.next_cursor)}&limit=${detail.turn_page.limit}`
      );
      if (activeCampaign.current !== campaignId) return;
      setDetail((current) => {
        if (current?.campaign.id !== campaignId) return current;
        const present = new Set(current.turns.map((turn) => turn.id));
        return { ...current, turns: [...older.turns.filter((turn) => !present.has(turn.id)), ...current.turns],
          turn_page: older.turn_page };
      });
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    } finally {
      setMutationPending(null);
    }
  }, [campaignId, detail, mutationPending]);

  const rest = useCallback(async (kind: "short" | "long", hitDice = 1) => {
    if (!campaignId || mutationPending || state.streaming || state.pendingRoll || state.retry || detail?.encounter?.status === "active") return;
    setMutationPending(`rest-${kind}`);
    try {
      await postJson(`/campaigns/${campaignId}/rest`, { kind, hit_dice: kind === "short" ? hitDice : 0 });
      await refreshDetail(campaignId);
      await onOperationSettled?.();
    } catch (error: unknown) {
      try { await refreshDetail(campaignId); } catch { /* Preserve the mutation error. */ }
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    } finally {
      setMutationPending(null);
    }
  }, [campaignId, detail?.encounter?.status, mutationPending, onOperationSettled, refreshDetail, state.pendingRoll, state.retry, state.streaming]);

  const forage = useCallback(async () => {
    if (!campaignId || mutationPending || state.streaming || state.pendingRoll || state.retry || detail?.encounter?.status === "active") return;
    setMutationPending("forage");
    try {
      await postJson(`/campaigns/${campaignId}/forage`);
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    } finally {
      setMutationPending(null);
    }
  }, [campaignId, detail?.encounter?.status, mutationPending, refreshDetail, state.pendingRoll, state.retry, state.streaming]);

  const downtime = useCallback(async (activity: string, days: number, topic: string) => {
    if (!campaignId || mutationPending || state.streaming || state.pendingRoll || state.retry || detail?.encounter?.status === "active") return;
    setMutationPending("downtime");
    try {
      await postJson(`/campaigns/${campaignId}/downtime`, { activity, days, topic });
      await refreshDetail(campaignId);
      await onOperationSettled?.();
    } catch (error: unknown) {
      try { await refreshDetail(campaignId); } catch { /* Preserve the mutation error. */ }
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    } finally {
      setMutationPending(null);
    }
  }, [campaignId, detail?.encounter?.status, mutationPending, onOperationSettled, refreshDetail, state.pendingRoll, state.retry, state.streaming]);

  const workAtBench = useCallback(async (request: BenchRequest) => {
    if (!campaignId || mutationPending || state.streaming || state.pendingRoll || state.retry || detail?.encounter?.status === "active") return;
    setMutationPending("downtime");
    try {
      await postJson(`/campaigns/${campaignId}/craft`, request);
      await refreshDetail(campaignId);
      await onOperationSettled?.();
    } catch (error: unknown) {
      try { await refreshDetail(campaignId); } catch { /* Preserve the mutation error. */ }
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    } finally {
      setMutationPending(null);
    }
  }, [campaignId, detail?.encounter?.status, mutationPending, onOperationSettled, refreshDetail, state.pendingRoll, state.retry, state.streaming]);

  const bench = useMemo<BenchApi | undefined>(() => campaignId ? {
    load: () => getJson<Bench>(`/campaigns/${campaignId}/craft`),
    pick: (trade) => postJson<Bench>(`/campaigns/${campaignId}/craft`, { do: "pick", trade }),
    work: workAtBench
  } : undefined, [campaignId, workAtBench]);

  const setPlotPull = useCallback(async (pull: PlotPull) => {
    if (!campaignId) return;
    try {
      await patchJson(`/campaigns/${campaignId}/adventure/pull`, { pull });
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    }
  }, [campaignId, refreshDetail]);

  const takeUpStory = useCallback(async (story: number) => {
    if (!campaignId) return;
    await postJson(`/campaigns/${campaignId}/adventure`, { story });
    await refreshDetail(campaignId);
  }, [campaignId, refreshDetail]);

  const turnThePage = useCallback(async () => {
    if (!campaignId) return;
    try {
      await postJson(`/campaigns/${campaignId}/adventure/on`, {});
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    }
  }, [campaignId, refreshDetail]);

  const spendAbilityIncrease = useCallback(async (characterId: number, abilities: string[]) => {
    if (!campaignId) return;
    try {
      await postJson(`/campaigns/${campaignId}/characters/${characterId}/ability-increase`, { abilities });
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    }
  }, [campaignId, refreshDetail]);

  const loadSubclasses = useCallback(async (): Promise<PathCatalog> => getJson<PathCatalog>("/subclasses"), []);
  const loadStyles = useCallback(async (): Promise<PathOption[]> => getJson<PathOption[]>("/fighting-styles"), []);

  const characterChoice = useCallback(async (characterId: number, path: string, body: object) => {
    if (!campaignId) return;
    try {
      await postJson(`/campaigns/${campaignId}/characters/${characterId}/${path}`, body);
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    }
  }, [campaignId, refreshDetail]);
  const uploadPortrait = useCallback(async (characterId: number, file: File) => {
    if (!campaignId) return;
    try {
      await uploadFile(`/campaigns/${campaignId}/characters/${characterId}/portrait`, file);
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    }
  }, [campaignId, refreshDetail]);
  const removePortrait = useCallback(async (characterId: number) => {
    if (!campaignId) return;
    try {
      await deleteJson(`/campaigns/${campaignId}/characters/${characterId}/portrait`);
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    }
  }, [campaignId, refreshDetail]);
  const callItANight = useCallback(async (): Promise<NightTally | undefined> => {
    if (!campaignId) return undefined;
    try {
      const tally = await postJson<NightTally>(`/campaigns/${campaignId}/session/end`);
      await refreshDetail(campaignId);
      return tally;
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
      return undefined;
    }
  }, [campaignId, refreshDetail]);
  const drop = useCallback((characterId: number, item: string, amount: number) => characterChoice(characterId, "drop", { item, amount }), [characterChoice]);
  const give = useCallback((characterId: number, item: string, amount: number, to: number) => characterChoice(characterId, "give", { item, amount, to }), [characterChoice]);
  const setOrders = useCallback((characterId: number, orders: string) => characterChoice(characterId, "orders", { orders }), [characterChoice]);
  const takeFeat = useCallback((characterId: number, feat: string, ability: string) => characterChoice(characterId, "feat", { feat, ability }), [characterChoice]);
  const pickSkill = useCallback((characterId: number, skill: string, expertise: boolean) => characterChoice(characterId, "skill", { skill, expertise }), [characterChoice]);
  const pickLanguage = useCallback((characterId: number, language: string) => characterChoice(characterId, "language", { language }), [characterChoice]);
  const chooseSpells = useCallback((characterId: number, choice: object) => characterChoice(characterId, "spells", choice), [characterChoice]);
  const setReaction = useCallback((characterId: number, spell: string, on: boolean) => characterChoice(characterId, "reaction", { spell, on }), [characterChoice]);
  const copyScroll = useCallback((characterId: number, spell: string) => characterChoice(characterId, "copy-scroll", { spell }), [characterChoice]);
  const chooseStyle = useCallback((characterId: number, style: string) => characterChoice(characterId, "fighting-style", { style }), [characterChoice]);
  const attune = useCallback((characterId: number, item: string, on: boolean) => characterChoice(characterId, "attune", { item, on }), [characterChoice]);
  const applyItem = useCallback((characterId: number, item: string, choice?: string) => characterChoice(characterId, "use", choice ? { item, choice } : { item }), [characterChoice]);
  const wield = useCallback((characterId: number, item: string) => characterChoice(characterId, "wield", { item }), [characterChoice]);

  const chooseSubclass = useCallback(async (characterId: number, subclass: string) => {
    if (!campaignId) return;
    try {
      await postJson(`/campaigns/${campaignId}/characters/${characterId}/subclass`, { subclass });
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    }
  }, [campaignId, refreshDetail]);

  const choosePath = useCallback((characterId: number, choice: string, picks: string[]) =>
    characterChoice(characterId, "path-choice", { choice, picks }), [characterChoice]);
  const classAct = useCallback((characterId: number, act: string) => characterChoice(characterId, "class-act", { act }), [characterChoice]);

  const loadRevive = useCallback(async (): Promise<ReviveOption[]> => {
    if (!campaignId) return [];
    return getJson<ReviveOption[]>(`/campaigns/${campaignId}/revivify`);
  }, [campaignId]);

  const revive = useCallback(async (fallenId: number, casterId: number): Promise<string> => {
    if (!campaignId) return "";
    const result = await postJson<{ message: string }>(`/campaigns/${campaignId}/revivify`,
      { fallen_id: fallenId, caster_id: casterId });
    await refreshDetail(campaignId);
    return result.message;
  }, [campaignId, refreshDetail]);

  const market = useMemo(() => campaignId ? {
    load: () => getJson<MarketView>(`/campaigns/${campaignId}/market`),
    buy: async (heroId: number, item: string, quantity: number) =>
      (await postJson<{ note: string }>(`/campaigns/${campaignId}/characters/${heroId}/buy`, { item, quantity })).note,
    sell: async (heroId: number, item: string, quantity: number) =>
      (await postJson<{ note: string }>(`/campaigns/${campaignId}/characters/${heroId}/sell`, { item, quantity })).note,
    done: async () => { await refreshDetail(campaignId); }
  } : undefined, [campaignId, refreshDetail]);

  const jobs = useMemo(() => campaignId ? {
    take: async (job: string) => {
      const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/jobs/take`, { job });
      await refreshDetail(campaignId);
      return note;
    },
    hire: async (job: string) => {
      const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/jobs/hire`, { job });
      await refreshDetail(campaignId);
      return note;
    },
    letGo: async (id: number) => {
      const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/jobs/${id}/dismiss`, {});
      await refreshDetail(campaignId);
      return note;
    },
    haggle: async (job: string) => {
      const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/jobs/haggle`, { job });
      await refreshDetail(campaignId);
      return note;
    }
  } : undefined, [campaignId, refreshDetail]);

  const ending = useMemo(() => campaignId ? {
    write: async (wish: string) => {
      const { page } = await postJson<{ page: string }>(`/campaigns/${campaignId}/epilogue`, { wish });
      await refreshDetail(campaignId);
      return page;
    },
    keep: async (id: number) => {
      const hero = await postJson<{ name: string; level: number }>(`/campaigns/${campaignId}/characters/${id}/keep`, {});
      return `${hero.name} is in your Hero Library now, level ${hero.level}, with everything they own.`;
    }
  } : undefined, [campaignId, refreshDetail]);

  const takeFind = useCallback(async (items: string[] | null): Promise<string> => {
    if (!campaignId) return "";
    const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/finds/take`, { items });
    await refreshDetail(campaignId);
    return note;
  }, [campaignId, refreshDetail]);

  const offers = useMemo(() => campaignId ? {
    accept: async (item: string) => {
      const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/offers/accept`, { item });
      await refreshDetail(campaignId);
      return note;
    },
    haggle: async (item: string) => {
      const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/offers/haggle`, { item });
      await refreshDetail(campaignId);
      return note;
    }
  } : undefined, [campaignId, refreshDetail]);

  const putIn = useCallback(async (venture: string, gold: number): Promise<string> => {
    if (!campaignId) return "";
    const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/ventures`, { venture, gold });
    await refreshDetail(campaignId);
    return note;
  }, [campaignId, refreshDetail]);

  const workDevice = useCallback(async (move: { do: string; move?: unknown }): Promise<string> => {
    if (!campaignId) return "";
    const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/device`, move);
    await refreshDetail(campaignId);
    return note;
  }, [campaignId, refreshDetail]);

  const dig = useCallback(async (map: string, x: number, y: number): Promise<string> => {
    if (!campaignId) return "";
    const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/dig`, { map, x, y });
    await refreshDetail(campaignId);
    return note;
  }, [campaignId, refreshDetail]);

  const oldScore = useCallback(async (what: NemesisMove): Promise<string> => {
    if (!campaignId) return "";
    const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/nemesis`, { do: what });
    await refreshDetail(campaignId);
    return note;
  }, [campaignId, refreshDetail]);

  const sail = useCallback(async ({ name, ...move }: ShipMove): Promise<string> => {
    if (!campaignId) return "";
    const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/ship`, move);
    if (move.do === "buy" && name?.trim()) await postJson(`/campaigns/${campaignId}/ship`, { do: "rename", what: name.trim() });
    await refreshDetail(campaignId);
    return note;
  }, [campaignId, refreshDetail]);

  const walk = useCallback(async (move: JourneyMove): Promise<string> => {
    if (!campaignId) return "";
    const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/journey`, move);
    await refreshDetail(campaignId);
    return note;
  }, [campaignId, refreshDetail]);

  const hunt = useCallback(async (move: HuntMove): Promise<string> => {
    if (!campaignId) return "";
    const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/hunt`, move);
    await refreshDetail(campaignId);
    return note;
  }, [campaignId, refreshDetail]);

  const rule = useCallback(async (move: RealmMove): Promise<string> => {
    if (!campaignId) return "";
    const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/realm`, move);
    await refreshDetail(campaignId);
    return note;
  }, [campaignId, refreshDetail]);

  const goThrough = useCallback(async (move: WorldMove): Promise<string> => {
    if (!campaignId) return "";
    const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/world`, move);
    await refreshDetail(campaignId);
    return note;
  }, [campaignId, refreshDetail]);

  const nameTown = useCallback(async (name: string): Promise<string> => {
    if (!campaignId) return "";
    const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/town`, { name });
    await refreshDetail(campaignId);
    return note;
  }, [campaignId, refreshDetail]);

  const steal = useCallback(async (move: CrimeMove): Promise<string> => {
    if (!campaignId) return "";
    const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/crime`, move);
    await refreshDetail(campaignId);
    return note;
  }, [campaignId, refreshDetail]);

  const runAfter = useCallback(async (move: string, who: number): Promise<void> => {
    if (!campaignId) return;
    await postJson(`/campaigns/${campaignId}/chase`, { do: move, who });
    await refreshDetail(campaignId);
  }, [campaignId, refreshDetail]);

  const standBy = useCallback(async (who: number, way: number): Promise<string> => {
    if (!campaignId) return "";
    const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/bond`, { who, way });
    await refreshDetail(campaignId);
    return note;
  }, [campaignId, refreshDetail]);

  const talkToBlade = useCallback(async (words: string): Promise<string> => {
    if (!campaignId) return "";
    const { answer } = await postJson<{ answer: string }>(`/campaigns/${campaignId}/spirit`, { words });
    await refreshDetail(campaignId);
    return answer;
  }, [campaignId, refreshDetail]);

  const evening = useMemo(() => campaignId ? {
    bones: (move: { do: string; who?: string; stake?: number; face?: number }) => postJson<BonesTable>(`/campaigns/${campaignId}/bones`, move),
    contest: (contest: number, how: "steady" | "all_out") => postJson<FeastView>(`/campaigns/${campaignId}/feast`, { contest, how }),
    fight: async (bet: number) => {
      const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/pit`, { bet });
      await refreshDetail(campaignId);
      return note;
    },
    wait: async () => {
      const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/evening/wait`, {});
      await refreshDetail(campaignId);
      return note;
    },
    done: async () => { await refreshDetail(campaignId); }
  } : undefined, [campaignId, refreshDetail]);

  const buyNews = useMemo(() => campaignId ? async () => {
    const sheet = await postJson<Sheet>(`/campaigns/${campaignId}/news`, {});
    await refreshDetail(campaignId);
    return sheet;
  } : undefined, [campaignId, refreshDetail]);

  const post = useMemo(() => campaignId ? {
    send: async (to: string, text: string) => {
      await postJson(`/campaigns/${campaignId}/post`, { to, text });
      await refreshDetail(campaignId);
    },
    read: async (id: number) => {
      await postJson(`/campaigns/${campaignId}/post/${id}/read`, {});
      await refreshDetail(campaignId);
    }
  } : undefined, [campaignId, refreshDetail]);

  const riches = useMemo(() => campaignId ? {
    business: async (what: string, holding: string, name = "") => {
      const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/holdings`, name ? { what, holding, name } : { what, holding });
      await refreshDetail(campaignId);
      return note;
    },
    payBack: async (debt: number) => {
      const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/debts/pay`, { debt });
      await refreshDetail(campaignId);
      return note;
    },
    writeBack: async (name: string, answer: string) => {
      const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/letters`, { name, answer });
      await refreshDetail(campaignId);
      return note;
    }
  } : undefined, [campaignId, refreshDetail]);

  const bastion = useMemo(() => campaignId ? {
    load: () => getJson<BastionView>(`/campaigns/${campaignId}/bastion`),
    /** "" founds it; "order", "room", "build", "answer" and "week" run it. */
    send: (what: string, body: Record<string, unknown>) =>
      postJson<BastionView>(`/campaigns/${campaignId}/bastion${what ? `/${what}` : ""}`, body),
    done: async () => { await refreshDetail(campaignId); }
  } : undefined, [campaignId, refreshDetail]);

  const magic = useMemo(() => campaignId ? {
    cast: async (casterId: number, request: CastRequest) => {
      const { note } = await postJson<{ note: string }>(`/campaigns/${campaignId}/characters/${casterId}/cast`, request);
      await refreshDetail(campaignId);
      return note;
    },
    letGo: async (casterId: number, spell: string) => {
      await postJson(`/campaigns/${campaignId}/characters/${casterId}/let-go`, { spell });
      await refreshDetail(campaignId);
    }
  } : undefined, [campaignId, refreshDetail]);

  const loadHealing = useCallback(async (): Promise<HealOption[]> => {
    if (!campaignId) return [];
    return getJson<HealOption[]>(`/campaigns/${campaignId}/healing`);
  }, [campaignId]);

  const heal = useCallback(async (healerId: number, method: string, targetId: number): Promise<string> => {
    if (!campaignId) return "";
    const result = await postJson<{ message: string }>(`/campaigns/${campaignId}/healing`,
      { healer_id: healerId, method, target_id: targetId });
    await refreshDetail(campaignId);
    return result.message;
  }, [campaignId, refreshDetail]);

  const setAvoid = useCallback(async (text: string) => {
    if (!campaignId) return;
    try {
      await patchJson(`/campaigns/${campaignId}/avoid`, { text });
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    }
  }, [campaignId, refreshDetail]);

  const setWantedMore = useCallback(async (text: string) => {
    if (!campaignId) return;
    try {
      await patchJson(`/campaigns/${campaignId}/wanted-more`, { text });
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    }
  }, [campaignId, refreshDetail]);

  const playAs = useCallback(async (characterId: number) => {
    if (!campaignId) return;
    try {
      await postJson(`/campaigns/${campaignId}/characters/${characterId}/lead`);
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    }
  }, [campaignId, refreshDetail]);

  const takeTheVow = useCallback(async () => {
    if (!campaignId) return;
    try {
      await postJson(`/campaigns/${campaignId}/one-life`);
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    }
  }, [campaignId, refreshDetail]);

  const innerVoices = useMemo(() => ({
    choose: async (voices: string[]) => {
      if (!campaignId) return;
      try {
        await patchJson(`/campaigns/${campaignId}/inner`, { voices });
        await refreshDetail(campaignId);
      } catch (error: unknown) {
        dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
      }
    },
    /** Giving in, or not. What comes back is the move to make, or nothing. */
    answer: async (giveIn: boolean) => {
      if (!campaignId) return "";
      try {
        const said = await postJson<{ move: string; earned: boolean }>(`/campaigns/${campaignId}/inner/answer`, { give_in: giveIn });
        await refreshDetail(campaignId);
        return said.move;
      } catch (error: unknown) {
        dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
        return "";
      }
    }
  }), [campaignId, refreshDetail]);

  const setHeroGoal = useCallback(async (text: string) => {
    if (!campaignId) return;
    try {
      await patchJson(`/campaigns/${campaignId}/hero-goal`, { text });
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    }
  }, [campaignId, refreshDetail]);

  const setSpokenOf = useCallback(async (word: string) => {
    if (!campaignId) return;
    try {
      await patchJson(`/campaigns/${campaignId}/spoken-of`, { word });
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    }
  }, [campaignId, refreshDetail]);

  const searchStory = useCallback(async (query: string): Promise<StoryHit[]> => {
    if (!campaignId) return [];
    return getJson<StoryHit[]>(`/campaigns/${campaignId}/search?q=${encodeURIComponent(query)}`);
  }, [campaignId]);

  const editFacts = useCallback(async (change: { add?: string; remove?: string; pin?: string; unpin?: string }) => {
    if (!campaignId) return;
    try {
      await patchJson(`/campaigns/${campaignId}/facts`, change);
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    }
  }, [campaignId, refreshDetail]);

  const askGm = useCallback(async (question: string): Promise<string> => {
    if (!campaignId) return "";
    try {
      const { answer } = await postJson<{ answer: string }>(`/campaigns/${campaignId}/ask`, { question });
      await refreshDetail(campaignId);
      return answer;
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
      return "";
    }
  }, [campaignId, refreshDetail]);

  const listenRumours = useCallback(async () => {
    if (!campaignId) return;
    try {
      await postJson(`/campaigns/${campaignId}/rumours`);
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    }
  }, [campaignId, refreshDetail]);

  const newIdeas = useCallback(async () => {
    if (!campaignId) return;
    try {
      await postJson(`/campaigns/${campaignId}/suggestions`);
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    }
  }, [campaignId, refreshDetail]);

  const setNotes = useCallback(async (text: string) => {
    if (!campaignId) return;
    try {
      await patchJson(`/campaigns/${campaignId}/notes`, { text });
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    }
  }, [campaignId, refreshDetail]);

  const chooseSuccessor = useCallback(async (heroId: number) => {
    if (!campaignId || mutationPending) return;
    setMutationPending("successor");
    try {
      await postJson(`/campaigns/${campaignId}/successor`, { hero_id: heroId });
      await refreshDetail(campaignId);
      await onOperationSettled?.();
    } catch (error: unknown) {
      try { await refreshDetail(campaignId); } catch { /* Preserve the mutation error. */ }
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    } finally {
      setMutationPending(null);
    }
  }, [campaignId, mutationPending, onOperationSettled, refreshDetail]);

  const retell = useCallback(async (note?: string) => {
    if (!campaignId || mutationPending || state.streaming || state.pendingRoll || state.retry) return;
    let action = "";
    try {
      action = (await postJson<{ action: string }>(`/campaigns/${campaignId}/retell`, note ? { note } : undefined)).action;
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
      return;
    }
    if (action) await submitAction(action);
  }, [campaignId, mutationPending, refreshDetail, state.pendingRoll, state.retry, state.streaming, submitAction]);

  const takeBack = useCallback(async () => {
    if (!campaignId || mutationPending || state.streaming || state.pendingRoll || state.retry) return;
    try {
      const { action } = await postJson<{ action: string }>(`/campaigns/${campaignId}/retell`);
      await refreshDetail(campaignId);
      if (action) setAction(action);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    }
  }, [campaignId, mutationPending, refreshDetail, setAction, state.pendingRoll, state.retry, state.streaming]);

  const clearAsked = useCallback(async () => {
    if (!campaignId) return;
    try {
      await deleteJson(`/campaigns/${campaignId}/ask`);
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    }
  }, [campaignId, refreshDetail]);

  const newOpening = useCallback(async () => {
    if (!campaignId || mutationPending || state.streaming || state.pendingRoll || state.retry) return;
    try {
      await postJson(`/campaigns/${campaignId}/opening/reset`);
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
      return;
    }
    await runOperation({ kind: "opening", campaignId, idempotencyKey: createIdempotencyKey() }, false);
  }, [campaignId, mutationPending, refreshDetail, runOperation, state.pendingRoll, state.retry, state.streaming]);

  const forgetPerson = useCallback(async (name: string) => {
    if (!campaignId) return;
    try {
      await postJson(`/campaigns/${campaignId}/people/forget`, { name });
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    }
  }, [campaignId, refreshDetail]);

  const takeUpQuest = useCallback(async (questId: number) => {
    if (!campaignId || mutationPending || state.streaming || state.pendingRoll || state.retry) return;
    setMutationPending(`quest-${questId}`);
    try {
      await postJson(`/campaigns/${campaignId}/quests/${questId}/take-up`);
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    } finally {
      setMutationPending(null);
    }
  }, [campaignId, mutationPending, refreshDetail, state.pendingRoll, state.retry, state.streaming]);

  const abandonQuest = useCallback(async (questId: number) => {
    if (!campaignId || mutationPending || state.streaming || state.pendingRoll || state.retry) return;
    setMutationPending(`quest-${questId}`);
    try {
      await postJson(`/campaigns/${campaignId}/quests/${questId}/abandon`);
      await refreshDetail(campaignId);
    } catch (error: unknown) {
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    } finally {
      setMutationPending(null);
    }
  }, [campaignId, mutationPending, refreshDetail, state.pendingRoll, state.retry, state.streaming]);

  const completeQuest = useCallback(async (questId: number) => {
    if (!campaignId || mutationPending || state.streaming || state.pendingRoll || state.retry) return;
    setMutationPending(`quest-${questId}`);
    try {
      await postJson(`/campaigns/${campaignId}/quests/${questId}/complete`);
      await refreshDetail(campaignId);
      await onOperationSettled?.();
    } catch (error: unknown) {
      try { await refreshDetail(campaignId); } catch { /* Preserve the mutation error. */ }
      dispatch({ type: "operation_error", message: errorMessage(error), retryable: false });
    } finally {
      setMutationPending(null);
    }
  }, [campaignId, mutationPending, onOperationSettled, refreshDetail, state.pendingRoll, state.retry, state.streaming]);

  return {
    detail,
    ending,
    state,
    mutationPending,
    dispatch,
    setAction,
    refreshDetail,
    submitAction,
    submitCombatAction,
    resolvePendingRoll,
    setPlotPull,
    takeUpStory,
    turnThePage,
    spendAbilityIncrease,
    setAvoid,
    setNotes,
    searchStory,
    market,
    bastion,
    jobs,
    offers,
    takeFind,
    putIn,
    riches,
    post,
    buyNews,
    evening,
    workDevice,
    dig,
    oldScore,
    standBy,
    runAfter,
    sail,
    steal, walk, hunt, rule, goThrough, nameTown,
    talkToBlade,
    bench,
    magic,
    loadHealing,
    heal,
    loadRevive,
    revive,
    loadSubclasses,
    chooseSubclass,
    choosePath,
    classAct,
    pickSkill,
    pickLanguage,
    chooseSpells,
    setReaction,
    copyScroll,
    takeFeat,
    loadStyles,
    chooseStyle,
    wield,
    attune,
    applyItem,
    retry,
    cancel,
    loadOlderTurns,
    rest,
    downtime,
    forage,
    askGm,
    editFacts,
    completeQuest,
    abandonQuest,
    takeUpQuest,
    setSpokenOf,
    forgetPerson,
    retell,
    newOpening,
    clearAsked,
    setOrders,
    give,
    drop,
    callItANight,
    takeBack,
    listenRumours,
    newIdeas,
    setWantedMore,
    setHeroGoal,
    innerVoices,
    takeTheVow,
    playAs,
    uploadPortrait,
    removePortrait,
    chooseSuccessor,
    generateOpening
  };
}
