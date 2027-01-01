/** "You open the door" becomes "I open the door", for whoever likes their story as a diary. Only what's told is
 *  changed, never what somebody says. English makes this easy: "you" and "I" take the same verbs, except for "are". */

const OPEN = /[“"]/;
const CLOSE: Record<string, string> = { "“": "”", "\"": "\"" };

/** After these, "you" is who something's done to. */
const TO = new Set(("to at for with from of on upon in into onto by behind beside besides near toward towards against between among about around past over under above below " +
  "beneath through across along off inside outside within without opposite alongside except despite regarding concerning").split(" "));
/** After these it may be either, and what follows decides: "before you can speak", "the man before you". */
const EITHER = new Set("before after until till since as like than but and or".split(" "));
/** Verbs that do something to somebody. Their forms are made below. */
const DOES_TO = ("give watch ask tell see let hand offer show lead follow help hear make take bring pull push leave reach meet greet eye study regard catch hit strike stop hold keep want " +
  "need allow invite beckon remind warn thank pass send throw buy sell pay owe cost grant guide join know miss notice spot surround touch turn wish wake " +
  "cover draw drag face find forgive frighten grab hide hurt kiss knock lift love hate mistake nudge observe order pin please press promise protect question refuse release rush save scare " +
  "serve shake shove slap soak startle steady strain swallow teach tease tempt threaten trust tug unsettle urge usher welcome strike chill warm wrap engulf envelop escort examine fix expect direct " +
  "consider believe call carry challenge charge choke circle claim drive fear fill force give guide itch join judge leave lick make measure move offer overwhelm pat pick pinch poke " +
  "prod reassure recognize reward rob root seize shield size sting stun suit summon support surprise suspect tap taunt tickle toss trip trouble understand unnerve untie use wave " +
  "assure inform instruct advise convince persuade motion command forbid leave cost spare deny fetch pour read sing toss lend feed blind burn bite scratch drench freeze").split(" ");
const IRREGULAR = ("gave gives given told saw seen let led heard made took taken brought left met caught hit struck held kept paid sent threw thrown bought sold knew known woke woken drew drawn found " +
  "forgave hid hurt shook shaken taught drove chose bit bitten froze frozen sang read lent fed forgot understood").split(" ");
const DOING = new Set<string>(IRREGULAR);
for (const verb of DOES_TO) {
  const root = verb.replace(/e$/, "");
  const double = /^[a-z]*[^aeiou][aeiou][bdgmnprt]$/.test(verb) ? verb + verb.at(-1) : root;
  const many = /(?:s|x|ch|sh|z)$/.test(verb) ? `${verb}es` : /[^aeiou]y$/.test(verb) ? `${verb.slice(0, -1)}ies` : `${verb}s`;
  const past = /[^aeiou]y$/.test(verb) ? `${verb.slice(0, -1)}ied` : `${double}ed`;
  for (const form of [verb, many, past, `${double}ing`]) DOING.add(form);
}
/** What can't come after a "you" that does something. */
const NOT_A_VERB = new Set(("a an the your his her its their this that these those some any every no my to at for with from of on in into by as and or but nor so if when while because " +
  "who whom whose which what where how why there here again back up down out away over off once twice today tonight now then too also alone either neither instead " +
  "through across along around past toward towards without behind like than until before after").split(" "));

const WORDS: Record<string, string> = {
  your: "my", yours: "mine", yourself: "myself", "you're": "I'm", "you've": "I've", "you'll": "I'll", "you'd": "I'd",
};

function cased(word: string, like: string): string {
  if (/^I(?:\b|')/.test(word)) return word;
  return /^[A-Z]/.test(like) ? word[0]!.toUpperCase() + word.slice(1) : word;
}

function told(text: string): string {
  const parts = text.replace(/’/g, "'").split(/(\b[A-Za-z]+(?:'[a-z]+)?\b)/); // words at the odd places
  const near = (at: number, step: 1 | -1): { word: string; cut: boolean } => {
    const between = parts[at + step] ?? "";
    return { word: (parts[at + 2 * step] ?? "").toLowerCase(), cut: /[.,;:!?—–()…\n]|\s-\s/.test(between) || parts[at + 2 * step] === undefined };
  };
  for (let at = 1; at < parts.length; at += 2) {
    const word = parts[at]!, low = word.toLowerCase();
    if (WORDS[low]) { parts[at] = cased(WORDS[low], word); continue; }
    if (low !== "you") continue;
    const before = near(at, -1), after = near(at, 1);
    const free = after.cut || NOT_A_VERB.has(after.word);
    let object = false;
    if (!before.cut) {
      if (TO.has(before.word)) object = true;
      else if (EITHER.has(before.word)) object = (free || /[a-z]{3}[^s]s$/.test(after.word)) && !/^(?:and|or|but)$/.test(before.word);
      else if (DOING.has(before.word)) object = true;
      else if (/^(?:is|was|isn't|wasn't|it's)$/.test(before.word)) object = free;
      else if (after.cut) object = !/^(?:are|were|am|do|does|did|can|could|will|would|should|so|neither|nor|[a-z]+n't)$/.test(before.word);
    }
    if (object) { parts[at] = "me"; continue; }
    parts[at] = "I";
    const be: Record<string, string> = { are: "am", were: "was", "aren't": "am not", "weren't": "wasn't" };
    if (!after.cut && be[after.word]) parts[at + 2] = be[after.word]!;
    else if (!after.cut && /^(?:both|all|still|also|only|already|never|always|now|then|certainly|suddenly|finally|barely|just|almost|nearly)$/.test(after.word)) {
      const further = near(at + 2, 1);
      if (!further.cut && be[further.word]) parts[at + 4] = be[further.word]!;
    }
    if (!before.cut && be[before.word] && parts[at - 2]) parts[at - 2] = cased(be[before.word]!, parts[at - 2]!);
  }
  return parts.join("").replace(/'/g, "’");
}

export function asDiary(text: string): string {
  let out = "", plain = "", at = 0;
  while (at < text.length) {
    const letter = text[at]!;
    if (!OPEN.test(letter)) { plain += letter; at += 1; continue; }
    const end = text.indexOf(CLOSE[letter]!, at + 1);
    if (end < 0) { plain += text.slice(at); break; }
    out += told(plain) + text.slice(at, end + 1);
    plain = "";
    at = end + 1;
  }
  return out + told(plain);
}
