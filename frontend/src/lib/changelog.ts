export type ChangelogEntry = { version: string; title: string; items: string[] };

/** Newest first. Plain words: this is what players read after an update. */
export const CHANGELOG: ChangelogEntry[] = [
  {
    version: "1.81.0",
    title: "Through to the End",
    items: [
      "A job that has gone on for eight scenes at the right place has a button of its own now: \"See “Take One Bite” through to its end.\" Press it, and what everybody has been waiting for happens in that very scene. 1.79 only asked the storyteller for it, and the storyteller didn't always listen.",
      "Where something has to be fought first, the button says so: \"Attack the giant rats!\""
    ]
  },
  {
    version: "1.80.0",
    title: "Where It Lies",
    items: [
      "Fixed: a scrap of paper picked up in the market turned out to be the poster from the inn's chimney. What's in writing is read where it lies now, and nowhere else.",
      "Fixed: a missing quotation mark was put in front of the narration, so that the reading voice had somebody describe their own eyes. It goes where the speech begins."
    ]
  },
  {
    version: "1.79.0",
    title: "An End in Sight",
    items: [
      "Fixed: what a job is about could stand in plain sight for a whole evening without the game noticing. After three scenes it's laid on the table now: \"Here for the taking\".",
      "Fixed: a job could go on forever at the right place. After eight scenes there the storyteller brings it to an end that you can reach with your next move.",
      "Agreeing to what somebody has just asked you for needs no dice any more. \"We need to talk in private.\" \"Lead the way.\" And off you go.",
      "The rehearsal no longer reports a fight as \"nothing has changed\", nor gold that still lies in its chest as gold that was lost."
    ]
  },
  {
    version: "1.78.0",
    title: "Nobody Spends It for You",
    items: [
      "Fixed: a baker who stood in the hero's way fought as the demon that was meant to sit in his oven. Whoever has a name and a shop fights like a person now.",
      "Fixed: the people at the place of a job could throw you out again and again, though you'd been sent there to help. Honest owners know that you're coming now, and let you work. Thefts and secret errands are as unwelcome as ever.",
      "Fixed: a scene could spend your money for you (\"You nod and hand over ten gold pieces\" when you had only walked up to the stables). It stops at the price now, and waits for your yes.",
      "Fixed: when you say that you rent, buy or hire something, the paying stays in the story.",
      "Fixed: a foe who brings a hero down is no longer announced with the name twice."
    ]
  },
  {
    version: "1.77.0",
    title: "Five More Roads",
    items: [
      "Five new adventures, which makes thirty. \"Number Eight\": a tourney in somebody else's armor, where the best knights keep losing on purpose (level 1).",
      "\"The Wolf They Made\": five hunters, fifty gold, and tracks that end at the church door (level 2). \"The Day-Before Island\": the first footprints on the beach are your own, and you haven't gone ashore yet (level 2).",
      "\"Nobody Leaves Gannet Rock\": break into a prison, and then try to get out again with everybody (level 3). \"Seven Candles Down\": six days under the mountains, through a city where light is a crime (level 5).",
      "Each of them comes with its own opening, people with voices of their own, a move that leads into each chapter, and letters to find. There's a new mood on the shelf as well: \"A good fight\".",
      "The ten stories that begin at once have letters and signs of their own now: twenty more, from the guest book of a snowed-in inn to the list in a paper crown.",
      "What the storyteller has shown twice in the last scenes isn't shown a third time. The boot under the bed may shift again when something comes of it.",
      "The storyteller no longer begins a scene with words that only you could have said.",
      "Fixed: somebody who was wary of an ambush was taken to make one, and the sergeant who had asked for help was the one they fought. Nobody strikes whoever has just thanked them any more, unless you say so.",
      "Talking to somebody needs no dice as long as you don't want anything of them yet.",
      "Nodding, sighing and looking over your shoulder need no dice any more, and a map can simply be followed. In a fight, somebody who was a woman a moment ago stays one.",
      "Every town has a news sheet of its own now, with a new issue every three days: 2 cp, under \"In town\". Headlines, notices, letters to the editor, and now and then your own name.",
      "What your hero has found in a place has been found. Nobody comes across the same little key under the same stone three times in one evening.",
      "Fixed: the rehearsal could show a better way of telling with numbers that looked worse. It shows the points that it's really judged by now.",
      "A long campaign loads about a quarter faster."
    ]
  },
  {
    version: "1.76.0",
    title: "In Writing",
    items: [
      "What's written down in the story is laid on the table: letters on paper, signs on boards, pages with ruled lines, inscriptions in stone. In the storybook too.",
      "The journal has a new list, \"Letters and writings\", with everything your hero has read, word for word. Campaigns that are under way have it from the start.",
      "Eighty-four letters, logbooks, signs and maps for the twenty-five adventures, all written by hand. Read Captain Marrek's logbook, Ilse's letter to her father or the list in the last taster's fist, and you see the thing itself. A good many of them know something.",
      "The game suggests reading what lies there, and \"Look for anything in writing here\" where there's something to find. Reading needs no dice. A letter that's read a second time still says the same.",
      "Letters to people you've met: write from the journal (People, \"Your post\"), pay the coach 2 sp, and a day or three later there's an answer in their own words. They remember what was written when you meet again, and somebody you've worked for may write first.",
      "\"My own idea\" shows the ten ready-made beginnings as buttons, and what you chose on a page is still there when you come back to it.",
      "Read aloud: each line is now spoken the way that stands beside it, whispers and shouts go to the right line, and everybody in an adventure has a voice of their own from the first scene.",
      "Looking needs no dice. Whoever looks under the bed sees who's under it, and looking at somebody is only a look. Finding what's hidden still takes a roll.",
      "In the open stories and your own, the storyteller is given the answer only when your hero is close to it: two clues, the right place, or face to face. Nobody lets slip in the third scene what they can't know.",
      "Going to see somebody about a job takes you to where they live or work, and no longer brings them to where you stand.",
      "When a chapter begins, one idea leads into it and the other two stay your own.",
      "Fixed: a job could be finished and paid in the same scene that it was taken in. Now it takes the day that it takes."
    ]
  },
  {
    version: "1.75.0",
    title: "Open to Anything",
    items: [
      "Ten stories that are open to anything. The first ten of “Try another idea”, from the snowed-in inn to the theater whose lead actor was a spy, now begin at once, with a scene of their own. And there's something behind them: who sits in the locked room, why the tortoises have stopped, who carries the green lamps. The storyteller knows it, there's a question in your quest log, and three clues lead to the answer.",
      "And they don't wait for you. Every eight scenes something happens in them that you haven't stopped: the horses are out in the snow, a second lamp is lit under the sea, the council votes for fire.",
      "And your own story gets something behind it as well. While you read the first scene, the storyteller works out who wants what, what happens next if nobody stops it, and three clues that lead there. You only notice that there's a bottom to it.",
      "The idea that leads into the next chapter of an adventure is golden now, and says so. “New ideas” keeps it.",
      "What has a price costs it. A rehearsing bard with fifteen gold pieces got a lute for a hundred and fifty, because nobody asked her to pay. Now it's paid when you say yes, or it stays where it was. If you've only looked, you've only looked.",
      "And nobody gives more for an old lute than a new one costs. The same bard sold it for a hundred and seventy-five gold pieces; a new one is thirty-five.",
      "When a check fails, something definite goes wrong. “You find nothing out of the ordinary” was the answer to every second search. Now a lamp goes out, somebody has been standing behind you for a while, or a perfectly good explanation points at the wrong person: sixty different troubles, and none of them twice in an evening.",
      "You can't fight a ghost that somebody has only told you about. “I attack the ghost!” in front of the theater's manager brought one into the room, and it killed a warlock.",
      "The fiddler is called Fitch Larkin, and stays Fitch Larkin. And whoever offers you work isn't a namesake of somebody in the adventure.",
      "Small things: one small silver coin is one silver piece, and no longer nine gold ones. “A hundred and fifty” is 150, where it was 50. A note can be read twice. A question isn't a lie. Asking the way needs no dice. Looking out for tracks is Perception, not Athletics. And whoever swings a warhammer at a boar's head is in a fight."
    ]
  },
  {
    version: "1.74.0",
    title: "First Words",
    items: [
      "An adventure begins with words that were written for it. All twenty-five have a first scene of their own now: somebody stands there, wants something, and something is wrong. It's there at once, without a minute of waiting, and with three first moves that fit. If you'd like another one, “Try another opening” still has the storyteller write it.",
      "And so does every chapter. When a new one begins, the first idea leads there (“Have yourself rowed out to Gull Rock.”), and whoever takes it reads the lines that the chapter opens with. All 105 of them were there before, and the storyteller read them out when it thought of it.",
      "Two hundred people find their own voices. Everybody in the twenty-five adventures now has a line in their own manner, which shows the storyteller how they talk: the troll who offers you a turnip, the clerk who came to count hedges, the forty-year-old boy who asks whether you've brought any post. They used to say, all of them, that it isn't safe here.",
      "Who is it, in the dark? A rehearsing cleric struck at “the shadow” between the crates of a rat-infested cellar, and a Shadow came, undead, and killed her. Now it's what lives there: the rats. And a ghost that is a man on a rope, as everybody in the playhouse knows, fights like a man.",
      "It smells of wet earth. In every second opening “the air is thick with the scent of” something. Now it smells of it. You don't “find yourself” in a kitchen any more either, you're in it, and nobody has to tell you that the tension is palpable.",
      "No dice for kindness. “Can I help with anything?” asked a cleric, rolled an 8, and was told to stay out of it. Whoever greets, thanks, offers help or only walks up to somebody wants nothing that could be refused.",
      "Two bandits guard a strongbox, and the strongbox stays with them until you've done something about it. Once it was in the pack at first sight, and its owner, who was in another town, paid for it.",
      "Small things: a snake that “doesn't attack, sensing your readiness to strike” doesn't attack. Nobody says “you failed to convince me”, as if they'd seen the dice. Quietly watching is Perception, and no Stealth. Whoever storms over and demands an answer uses Intimidation. And a rehearsal waits for you before it begins an evening, not after."
    ]
  },
  {
    version: "1.73.0",
    title: "At Home Somewhere",
    items: [
      "Fourteen new jobs, and each is at home somewhere. In the mountains: a bell that rings on clear days, a bellwether who went over the top, and footprints that start where you stopped to eat. In the woods: a kiln with a small wet handprint, and a white hind who has to be gone by Saturday. In a city: forty keys without an address, eleven cats singing in parts, and a sea-green trunk. In the desert, a well that answers with another name. By the sea, a figurehead who has stopped smiling. That makes 93.",
      "No more shipwrecks half an hour from a mountain pass: work that needs the sea, the snow or the desert only turns up where there is some.",
      "Ten new places to begin a story of your own: a town on the backs of six tortoises, a market for second-hand gods, a house with nine chimneys and eight fireplaces, and seven more. “Try another idea” shows them first.",
      "What you miss, nobody tells you. “The draft from the door is warm, but you fail to notice it” is gone. After a check that went wrong you hear what you do see, and what it costs.",
      "The story first. While the dead climb out of the market square, nobody suggests that you go and see somebody about a ferry. Ideas about other work wait until the adventure has come to a halt; the board is open all the same.",
      "A line that an adventure gives to be read out stands at the beginning, and once. One about seven courses and seven wines had turned up at the end of a scene with a vagrant in a prison.",
      "Listen to them. When the storyteller reads to you, people now speak the way they're told to: a whisper is a whisper, a shout is a shout, somebody in a hurry talks faster, the old farmer takes his time, and a troll takes even longer. There's a breath between two paragraphs as well.",
      "Nobody lends their voice to somebody else. As long as there are enough voices, everybody in a scene has one of their own, and keeps it for the whole campaign, also after you've closed the game. Whether it's a man or a woman who speaks, the game knows from the adventure and from the story, and no longer guesses.",
      "After a while, the way lies open. When you've been at the place of a job for eight moves and it still isn't done, the storyteller shows you something definite that would bring it about.",
      "A way that ends. On the third move of doing nothing but going on, you're there. A rehearsing paladin had climbed down the same well for six moves, and the steps always went on into the darkness.",
      "Small things: nobody gains Inspiration for “None” any more, asking somebody for clues needs no roll, and “You throw down their weapons” is “You lay down all weapons”."
    ]
  },
  {
    version: "1.72.0",
    title: "An Honest Table",
    items: [
      "A job with teeth. Twenty-odd jobs are about something that has to be beaten: rats, wolves, a toll gang, a clockwork sweeper. When it's beaten, the job is done, there and then. A rehearsing monk had killed the giant rat in the third move, got no pay for it, and was still clearing the same cellar thirty moves later.",
      "And what makes a place dangerous shows itself. Go at it (“I clear out the nest”) and it comes at once, without a roll for clearing. Only look around, and it comes after a while. Talk it round or slip past it, and it waits.",
      "When somebody strikes at you after a check that went wrong, it's a fight, with initiative and dice. In the story a skeleton's blade once grazed a bard's arm after a failed step, nobody had rolled for it, and she couldn't hit back.",
      "How hard is it, honestly? The referee said 15 to almost everything, whether you looked for a master's secret panel or at a note on a desk, and more than half of all checks failed. A closer look at one thing that lies in plain view is easy now (10), a search of a whole place stays 15, and what has been expertly hidden is 20. Where the 2024 rules have a number of their own, they keep it.",
      "You can walk. “Press on down the path and see where it leads” is no check any more, unless the stairs are broken, the ledge is narrow, or you're looking out for something on the way. Handing a letter to the one it's for takes no lie, and explaining something takes no nimble fingers.",
      "What you look at is shown to you. “Examine the note on her desk” used to end with her snatching it back. Now you read it: its words, or what's drawn on the map.",
      "What's agreed is agreed. When you've said yes to somebody, they don't ask you again three scenes later, offer the same pay and hand you the same key.",
      "An adventure knows its people. Josune Hale is a woman, stubborn and alive, and a storyteller who finds her dead beside a mill in the first chapter is asked for another scene. This goes for everybody in the twenty-five adventures who isn't dead or a ghost in them, and whoever is only spoken of in a chapter stays out of it until their time comes.",
      "Families. When Edmund Tallow spoke, his wife Agnes Tallow was remembered as having said it.",
      "Whoever goes to the undercroft is in the undercroft. When a scene stays at the market although you've left, it's told once more, where you are.",
      "Small things: asking around needs no roll. A job that you've only heard about isn't a quest until you take it. And the rat catcher carries a lantern, not a flashlight.",
      "A padlock doesn't open because you ask it nicely, unless it's that sort of padlock."
    ]
  },
  {
    version: "1.71.0",
    title: "The Audition",
    items: [
      "Auditions. Is there a better storyteller for your PC? In Settings → Rehearsals, another one that's installed can now tell the same twenty scenes as yours. You see side by side who makes fewer mistakes, how many seconds each needs and how much they write, and a few pairs of scenes wait for you to say which reads better, without knowing who wrote them. Nothing is changed until you choose.",
      "I want the box! Eleven jobs are about a thing: a strongbox, a parrot, an egg, a recipe. It's now really there to be found. A search that succeeds lays it out for the taking, it goes into your pack, Work and Loose ends tell you that you have it and whom to bring it to, and handing it over finishes the job. A rehearsing hero once held the strongbox in his hands and then looked for it for twenty moves more.",
      "A stand-off ends. Somebody who has gripped their sword and growled at you for three scenes names a price in the next one, gives way when your check succeeds, or means it at last. And if you walk away, you've walked away.",
      "Nobody new is called Elara any more, or Arlo, or Garth. Storytellers of this size know about ten names, and use them in every story. Strangers now get one of some two hundred that you haven't worn out yet. Whoever you've met keeps their name, and so does everybody that you name yourself.",
      "“Talk the job over with Edric Voss” goes to Edric Voss. In a boathouse full of bandits, a bandit used to answer.",
      "“I go to the boathouse”, said in the boathouse, leads further in, and nobody asks you for the sixth time what brings you back.",
      "Pay is shown before the work and handed over after it. People in the story liked to press fifty gold pieces into your hand before you had started, and the purse, rightly, knew nothing of it.",
      "“I raise my hand to summon a bolt of lightning” against a giant rat is a fight now, and not a check of what you know about magic. So is a rat that leaps toward you.",
      "One wooden box stays one wooden box. When a thing from the story that you carry already was looked at again, a second one could turn up in your pack. Arrows, rations and whatever a shop sells by the dozen may still come twice.",
      "The regular who plays the long rehearsal evenings fights as well: when talking and searching have led nowhere, they attack what guards the place.",
      "Small things: a comma before “he warns”, and the rehearsal's books no longer mistake a promise for pay."
    ]
  },
  {
    version: "1.70.0",
    title: "Five First Evenings",
    items: [
      "Five new adventures for a first evening. There were only two for level 1. Now there's also “Nobody Remembers Wednesday” (a village that has lost a day, on purpose), “The Goose War” (two villages, one goose, eighty pitchforks), “The Door Behind the Ovens” (a first dungeon under a bakery, with something down there that says please), “Seven Scarecrows” (they stand a little nearer to the house every morning) and “A Crown for One Evening” (you're about the same size as the missing prince, and supper is in an hour). Each has six or seven parts, its own people and secrets, and can be played at any level.",
      "What are you in the mood for? The shelf has twenty-five adventures now, and a row of buttons above them: a first evening, funny, mystery, dungeon, spooky, schemes, or the long road.",
      "You have a rope. When somebody in the story calls for something that's in your pack, such as a rope, a light or something to eat, the storyteller knows that you have it, and “Take the rope out of your pack” turns up among your ideas.",
      "A spell slot is only spent on a spell that was really spoken of. Calling upon the spirits of the earth used to cost a Shield.",
      "No roll for giving somebody a coin or a piece of bread, for asking for more information, or for putting a book back with a respectful nod.",
      "A storm that “grows more intense” for three scenes breaks in the fourth, and “the secrets still linger” is gone from the last line.",
      "A letter in the right hands is a letter delivered. When a job is only to carry something, handing it over in the right place finishes it, whatever becomes of the letter then. And a job is only lost by what happens to that job: a stranger who wouldn't take a letter once cost a hero the baron's dinner.",
      "What you put back is gone from your pack. A sword goes back into its sheath and stays yours.",
      "A level has to be dared for. A small task that the story made up on the way, and that ended without one check won or a fight, is done and brings no milestone. Jobs and the chapters of an adventure always count.",
      "The old tower looms twice, and then it just stands there. Sentences that only say once more how dark it is, or that it's still raining, go when the last scenes have said so already."
    ]
  },
  {
    version: "1.69.0",
    title: "The Long Evening",
    items: [
      "Long evenings in the rehearsals. Until now every practice evening ended after fourteen moves, so nobody had ever rehearsed what comes later. Every fourth evening is now played by a regular: they take a job for pay, go where it leads, rest when they're hurt and come back for the money, at any level up to the fifth.",
      "The rehearsal reads the books as well. After every move it compares the story with your sheet: gold that was handed over in the story and never reached the purse, hit points that can't be, a job that nobody can finish, a place that can't be reached. The report says how many jobs were seen through, and in how many moves.",
      "Somebody else's chest isn't a find. A box of old coins standing open in a widow's parlor used to end up in your purse while you were only talking to her.",
      "A clue is written down when the scene has really told it, one at a time. Before, half of the words were enough, and the note sometimes knew more than you did.",
      "No roll for a remark to a friend, for “Help Elara”, or for saying that five gold pieces sounds fair.",
      "While the dead climb out of the ground, nobody suggests asking what wool costs today. And the dead do arrive, even when a scene in between looks somewhere else.",
      "The story ends where it should: no list of options under the opening, no “What will you do?”, no “the path you take will determine …”. The buttons are there for that.",
      "“What are you up to now?” is asked once, and your hero no longer shakes their head or shrugs without you.",
      "Barbarians begin with four handaxes, as in the 2024 rules, and with one explorer's pack instead of a pack and everything in it."
    ]
  },
  {
    version: "1.68.0",
    title: "They Keep Their Word",
    items: [
      "People keep their word. “Keep him calm till morning and I'll pay you ten gold” is written down now: once something has gone well, whoever promised pays up in full when you meet, and “Ask Elara for the ten gold pieces you were promised” turns up among your ideas. Asking for what's yours needs no roll.",
      "Nobody says the same thing four times. When a speech has something new in it, the part that was said in the last few scenes is left out. Prices stay, and so does the answer when you ask again.",
      "You can't hand over what you don't have. Pull out a royal warrant that was never in your pack and the storyteller says so, kindly, instead of letting it open every door. What's inside your explorer's pack counts as yours.",
      "What is coming, comes. A tide that has been “rising fast” for three scenes reaches the deck in the fourth, a fire spreads and a storm breaks, without hurting you or taking a clue away.",
      "Somebody with work who isn't in the room is somebody to go and see: the idea says “Go and see Wat Pickering” and the story goes to them, so nobody else answers in their place.",
      "No more dice for asking the way, asking the news, asking a merchant's price, saying “I'll talk to him and see what I can do”, or turning to somebody with a determined look.",
      "A check that succeeds gives you something. If the scene ends with you still looking, it's written again with what you found.",
      "An animal that lunges with bared fangs, or a bite that barely misses you, starts a fight, as it should.",
      "Scenes end on something that happens: “the secrets remain hidden” and “the tension is palpable” are gone, and so are little tags that only name what a look has just shown.",
      "Your hero doesn't nod, agree and set off on their own in the middle of somebody else's speech, and a question that only you could have asked is left for you to ask.",
      "Rehearsals: each evening on the shelf now shows how the hero was at the end, with health, purse and pack, so you can see whether the story and the books agree."
    ]
  },
  {
    version: "1.67.0",
    title: "The Night Shift",
    items: [
      "A check without a skill no longer breaks your move. Plain Constitution in the cold, plain Strength at a door: for every hero, the whole move fell over with an error. The bot found it on its night shift, and its report now says what broke, and where.",
      "Nobody tells you the same secret five times. Your storyteller gets a list of what the person you're asking has told you already. They go on from there, or say that this is all they know.",
      "Fewer eyes. Every scene had somebody whose eyes narrowed, widened or darted about, and a voice that was low, steady or trembling. After two scenes of it, that's enough.",
      "More talk without dice: \"Talk to Gorm about the dangers inside\", introducing yourself, asking if somebody needs help, a hand on a shoulder. What you want from them still has to be won, and so does a better price than the one they named.",
      "Wolves that have howled for three scenes come. So do dead soldiers who only ever rattled their bones.",
      "\"Let's get to work\" is a yes to the job you've just been offered, and the money comes when the work is done, not before."
    ]
  },
  {
    version: "1.66.0",
    title: "They Remember You",
    items: [
      "Nobody rolls for opening their mouth. \"Talk to the harbormaster\" used to ask for Persuasion now and then, and a 3 on the die could cost you a job that she had just begged you to take. Talking, greeting, knocking and visiting are free. What you want from somebody still has to be won.",
      "People remember what they told you. When you go back to somebody, your storyteller now gets their own words from before. The miner who asked for your help in the morning won't greet you as a stranger in the evening.",
      "The same gesture isn't shown twice. Eyes that narrow in every scene, grips that tighten on the same dagger, lanterns that flicker again: what the last five scenes have shown already is left out, and so are descriptions that come back almost word for word.",
      "Ask somebody by name, and they answer. When a suggested action sends you to somebody with work, the scene goes to them, and nobody else answers in their place.",
      "Long scenes come in paragraphs, the opening has all its quotation marks, and it no longer ends with \"What will you do?\"",
      "A promise such as \"I'll get these people to safety\" counts as Persuasion and no longer as Deception.",
      "Danger arrives. A skeleton that has been clawing its way out of the same crack for three scenes is through, and it attacks. If you're standing there with your axe ready, it takes only two. Walk away, and you're away.",
      "A job counts as taken when you take the basket, say \"lead the way\" or promise to get it done. Before, you could carry out the whole job and nobody knew that they owed you anything.",
      "Your own move isn't told back to you. Instead of \"As you climb the sea stack towards the chapel, the hum grows louder\", the scene begins with the hum. And you notice things, without your \"keen senses\" being praised for it each time.",
      "Suggested actions are things that somebody can do. \"Notice the ship's cleanliness\" and \"Plan your next move\" are gone."
    ]
  },
  {
    version: "1.65.0",
    title: "Read What It Played",
    items: [
      "Read what it played. The evenings that your storyteller rehearses used to be thrown away. Now the newest twelve stay in Settings → Rehearsals, and you can read each from the first scene to the last move: who the hero was, what the bot tried, and how your storyteller dealt with it.",
      "American spelling everywhere. The game mixed \"armour\", \"grey\" and \"rumour\" with the American words of the rulebooks. About 400 sentences now agree: armor, gray, rumor, harbor, traveler. What you type is understood either way.",
      "Rehearsed adventures get proper titles, and the players that the bot pretends to be have better names."
    ]
  },
  {
    version: "1.64.0",
    title: "You Be the Judge",
    items: [
      "Which one reads better? The rehearsals now write some scenes in two ways: as your storyteller does by itself, and with what it has learned. Both begin alike and part where it matters. You choose without knowing which is which. Then you see the answer, and the words that were taken back.",
      "Rehearsals step aside for other games. When another program fills the screen or keeps the graphics card busy, the rehearsal stops, gives the card back, and looks again every few minutes. The time that it waits is added at the end.",
      "If your storyteller has become slow because something else was using the graphics card, the game notices, and loads it fresh in a quiet moment. Until now it could stay slow for the rest of the evening.",
      "The sentence check leaves your own choices alone. If you say that you help Wat set up, or offer old Berta help with her eggs, the scene may tell it. And when somebody else does something in a sentence that speaks for you, only your part goes and theirs stays.",
      "Once your storyteller has learned another way of telling, only the mistakes that it still makes count for what it tries next."
    ]
  },
  {
    version: "1.63.0",
    title: "Before You See It",
    items: [
      "The Game Master can look at every sentence before you see it. When it starts to speak for your hero, or ends on \"something is about to happen\", it takes back just that sentence and goes on from the last good one. The rehearsals find out whether that helps your storyteller, and if it helps twice, your own game tells that way too.",
      "Rehearsals try stronger things than lessons in words: telling more calmly or more freely, reading less of the story again before each scene, and looking at every sentence. Each has to help twice, and it has to be worth the wait. And a good lesson isn't thrown out any more because something else went wrong by chance.",
      "Every kind of mistake gets its turn now, and the storyteller doesn't try the same idea in other words all night.",
      "Good sentences aren't cut any more. \"As you ponder your next move, Harrow comes over\" keeps Harrow, and \"If you accept, the boat leaves with the tide\" stays as it is. Only what really decides something for your hero goes."
    ]
  },
  {
    version: "1.62.1",
    title: "Room on the Card",
    items: [
      "When the game switches from your own Ollama to its own storyteller, the old one now lets go of the graphics card first. Before, both could sit on it for up to ten minutes, and scenes came at a third of the speed.",
      "Two campaigns deleted right after each other each keep their own backup. Before, the second backup could take the place of the first."
    ]
  },
  {
    version: "1.62.0",
    title: "Who You Are",
    items: [
      "Play the whole party. With companions along, tick \"Play the whole party\" in a fight and their turns are yours too, with their own spells, moves and bonus actions. Whoever's turn it is, you're them; when the fight is over, your hero is your hero again. Off until you tick it.",
      "If your hero goes down in such a fight, the others fight on under your hand, instead of the game rolling it out without you.",
      "Play somebody else. On a companion's sheet under Party, a Play button lets you see the story through their eyes. Your hero comes along, and you can change back whenever you like, except in a fight.",
      "When a hero dies for good, it doesn't have to be a stranger who arrives: a companion who was there can go on with the story, and takes up their pack.",
      "One life: a vow for a hero at level 1, under Ways to play. No moves taken back, no scene told again. When they die, the story is over, and it gets its last page. Three new deeds go with it.",
      "Fights out loud. \"I attack the second goblin\", \"Fire Bolt at the big one\", \"Cure Wounds on Mara\", \"I hide\", \"let's get out of here\", or any trick that you can think of. The Game Master tells you each round without the sums, and says whose turn it is.",
      "What kind of hero: in the Journal under Your wishes, Talker, Thief, Fighter, Detective, Explorer, Helper, Villain or Clown tells the Game Master what to give you more of.",
      "Rehearsals are harder to please. A lesson now has to help twice, the second time on scenes that it wasn't tried on, before your storyteller uses it. The first long night showed why: of 34 lessons, two looked good, and that's about as many as luck alone would give. Lessons from before have to prove themselves again.",
      "Lessons can now also be said at the very end, right before the scene is written, and the report shows the exact words that were wrong.",
      "\"You agree to help\" isn't cut from a scene any more when helping was your own choice."
    ]
  },
  {
    version: "1.61.0",
    title: "Say It Out Loud",
    items: [
      "Ways to play. A new button beside Journal changes how you sit at the table, and each campaign keeps its own way. Out loud, Storybook, At the table, or the whole game as it was.",
      "Out loud: you speak, and the Game Master answers. When its voice has finished, the microphone listens, and what you say is your move. \"The second one\" takes the second suggestion, and \"say that again\", \"take that back\" and \"stop listening\" work too. Nobody has to type.",
      "Nothing that you say leaves your PC. It's written down right here (one download of 650 MB), it knows the names of the people in your story, and the sound isn't kept. In every other way to play there's a microphone beside the box, if you'd rather talk than type now and then.",
      "Storybook: only the story on a page, and a line to write on. No numbers, no panels, and the dice roll behind the screen.",
      "In whose words: \"You open the door\", or \"I open the door\" if you like your story as a diary.",
      "The voices in your hero's head. Pick one or two out of nine in the Journal: Greed, Pride, Fear, Mercy, Wrath, Curiosity, Doubt, Duty, Mischief. Now and then, one of them has something to say about the scene and a move ready. Giving in makes it, and earns Inspiration once a day.",
      "Rehearsals: your storyteller can practice while you sleep. In the settings, let it play by itself for half an hour or all night, on a copy of the game. It counts its own mistakes, tries a lesson against the worst one on the very same scenes, and keeps it only if it clearly helps. Each lesson stands there with its proof, and you can put any of them away.",
      "What a lesson can't mend goes into a report that you can save, for whoever builds the game. There's nothing of your own adventures in it.",
      "Settings → Your storyteller: if your Ollama makes trouble, the game can bring an engine of its own beside it, with the same storytellers, and go back again."
    ]
  },
  {
    version: "1.60.0",
    title: "Nothing Else to Install",
    items: [
      "Nothing else to install. The setup brings its own Python, and the game brings its own AI: open it, press one button, and it's on its way. Nobody needs to install Ollama any more, or know what that is.",
      "It looks at your graphics card and suggests one of three storytellers: the big one that this game was made with, one that's half the size and about twice as fast, and a little one for small cards. It says how much there is to bring, how long it will take, and whether there's room on your disk.",
      "A broken line doesn't matter. It goes on from where it was, also after you've closed the window, and you can make your hero in the meantime. What arrives is checked before it's used.",
      "You already have Ollama, so nothing changes for you. The game goes on using yours. If it's asleep when you open the game, the game wakes it, which used to be the commonest reason for \"Could not reach Ollama\".",
      "Settings → Your storyteller: try another one whenever you like, and change back in a second. It says how many words a second it writes on your PC.",
      "The AI ends when the game ends, even if the game crashes, so nothing stays behind on your graphics card.",
      "All three storytellers may be used for anything, also in a game that's sold."
    ]
  },
  {
    version: "1.59.0",
    title: "The Next Hill",
    items: [
      "War with the land next door. Once you've ruled for a while, the neighbor writes. You can write back very politely, send money, offer a duel at noon, or let them come. With a title you can also start one yourself: \"Go to war with …\" stands with the rest of your land.",
      "Then there are four weeks to get ready, and eight things to do with them: call your people up, drill them, hire soldiers, lie in a ditch and count tents, ask for help, dig, feed everybody well, or put a word in the wrong ear. Some take a roll with your own skills. Unprepared you'll probably lose, and well prepared you'll probably win.",
      "The day itself is five moments out of twenty-one, on a field that's drawn as it goes: fog, arrows, the bridge, their flag, a cook who'd like to know how many for supper. You can only be in one place. Some ways through are a roll, some are a real fight, and the line moves with what you do.",
      "It counts afterward. A won war brings gold, a village that says it has always been yours, and about a year of peace. A lost one costs half the coffers, goodwill, and something you've built, but never the land itself. Your people, the chronicle and the storyteller remember either way.",
      "\"I hit him\" starts a fight. The notes for the last version said so, and it wasn't true: one last check still said no. Now a blow at somebody who's standing there is a blow.",
      "If you fall in your own land, your own people carry you home. Nobody locks you up or robs you in your own valley.",
      "The nameless dead stay dead too. Two cultists whom you'd just killed used to be back for the next scene, unhurt.",
      "\"I turn into a bird\" before level 8 says why not, and which shapes you do know. The storyteller no longer tells it as if it had worked.",
      "Nobody rolls to sneak through a room where nobody is, and in empty old places the suggested actions are about the place, not about talking to people who aren't there."
    ]
  },
  {
    version: "1.58.0",
    title: "Ask, and Be Told",
    items: [
      "Ask, and be told. Type a question where your moves go, such as \"Can I turn into a bird?\" or \"How do I heal?\", and the game asks whether it's for the GM or for somebody in the story. The answer comes right there, and the story doesn't move. It works in a fight too.",
      "The rule itself stands under the answer, by the 2024 book. The GM also has your hero's real powers in front of it now, and what comes at the next levels. It had told a level 1 druid that she could turn into an animal. She can't until level 2, and nothing with wings before level 8.",
      "Look up a rule. How to play has a search at the top: type advantage, hide or spell slot and it says what that is in a few plain sentences. There are 117 of them, and the whole list is at the bottom.",
      "Fewer rolls for nothing. Following somebody who leads the way isn't Stealth, saying yes to somebody who asked for help isn't Persuasion, walking through a door isn't Insight, and you can look into the sack in your hands or read a letter without dice. Snatching that sack from under somebody's nose does take a roll now, and \"I hit him\" begins a fight.",
      "Work can be taken without the word yes: \"Sure, kid, I'll get your kite\", or setting out to where it is. Pay that the story promised you needs no Persuasion roll, and the same twenty gold pieces don't come three times.",
      "When a talk goes round in circles and three moves have brought nothing, something gives. In a ready-made adventure, that's the next real lead, said aloud.",
      "The scene ends where your hero would speak, also after \"You shake your head\". What your hero says is yours to say.",
      "A spell that you don't have ready doesn't shimmer. The storyteller used to cast it anyway. Now nothing comes, and the scene says so.",
      "The dead stay dead, and an open chest is open. A master of an old place whom you'd just killed used to get up in the next scene and go on threatening you.",
      "Old places: \"I go up the stairs\" takes the stairs on the map, \"out into the open\" takes you out, and nobody finds the way back sealed when it isn't. No two doors in one room look the same. If you don't make the jump over a pit, you're in the pit.",
      "Suggested actions fit the place and the hour. Ideas that you haven't tried come back before a bland one does, nobody sends you to meet someone where you already are, and there's no asking for market prices on a ghost ship.",
      "A meeting that you've kept is done: \"Meet at the old mill\" leaves your list once you've been there and talked.",
      "The town map knows what's yours: if you own a theater or a bank, that's the town's theater or bank. Your ships lie at the harbor, and your valley, hives and mines are outside the walls."
    ]
  },
  {
    version: "1.57.0",
    title: "Where Everything Is",
    items: [
      "The town on one sheet. The Journal draws your whole town now (under In town, or click on the place at the top of the screen): walls, streets, the sea if there is one, and every place that the story has named, by its name. Click on one to see what it's for, and Go there takes you. It's drawn from your own game, so nobody else has the same town.",
      "What the story hasn't named yet has a name all the same, and somebody behind the counter: fifteen kinds of place, from the smithy to the graveyard. The storyteller has the same list, so the smithy's still the same smithy next month, and there's no second one round the corner.",
      "It shows what's going on: where you are, what's busy at this hour, what's shut for the night, work on the notice board, a feast in the square, trouble at your businesses, where an old enemy is waiting, and who of yours lies in the graveyard. At night the lamps are lit.",
      "In old places the scene and the map agree. The storyteller liked corridors: it told of one where the map had a balcony with a very long drop, and of a way north that wasn't there. Now the room you come into is always told, and ways that don't exist are left out.",
      "People have heard of what you did, and not of what it's called. The storyteller used to get the titles of your deeds (\"There's a Hat\"), which said nothing to anybody. Now it hears that you killed a dragon, put an end to Vessa, hunted down Auntie Dusk, or are richer than anybody in history.",
      "An old enemy has more to do with their days: fourteen new things to hear about them, and not the same one twice in two weeks. The next one to come for you isn't somebody's sister again. Three hired hands are the first, the second and the third, so that you know whom you're hitting.",
      "What an enemy paid a fortune for was supposed to be a weapon with your name on it. It was a pair of boots. Now it's a weapon, one that you can use, and your name's on it.",
      "No roll for being paid what you were promised: bringing somebody in and asking for the sum on the notice is no feat of Persuasion. Asking for more still is.",
      "The book of your campaign begins its chapters with a capital letter, and your town has the name that the first page gave it."
    ]
  },
  {
    version: "1.56.0",
    title: "It Wasn't There on Tuesday",
    items: [
      "Doors to other worlds. From level 5 there's a door somewhere in town that wasn't there on Tuesday (the Journal has it under Places). It stays for ten days. Eight worlds lie behind it, with a sky of their own each: a wood that's a bit too loud, your own town with nobody in it, a place made of wheels, a hall where they fight all night and wake up fine, the nine courts below, a city of brass, a sea of stars, and one that isn't finished.",
      "Every world has one law, and it tells you: an hour isn't an hour in the Bright Wood; the Gray weighs on you; there's no luck in the Works, and every d20 is a 10; in the Loud Hall nobody stays down; in the Nine Courts you may sign for anything, and get the bill at the door; the City of Brass is as hot as it looks; in the Silver Sea you go as fast as you think; and in the Unmade nobody knows how hard a thing is until you've done it.",
      "There are 48 scenes in there, with three or more ways to go about each. What goes right earns a mark, and at the heart of every world somebody takes marks: for a charm, for something useful, or for a blessing that's yours for good. Or follow the thread home, whenever you like.",
      "He, she or they: say once how people speak of your hero, when you make one or later in the Journal under Your wishes. Nobody says 'sir' to a heroine after that, and a land's title follows.",
      "Quests that went quiet are put away. A storyteller opens one for every odd boulder, and a hundred scenes later it was still turning up in the scenery. What nobody has mentioned for eighty turns goes into a drawer in the Journal, and comes out again with one click. Looking into something that's yours by now is over too.",
      "By the book: Hypnotic Pattern isn't sleep. Whoever stares at the colors loses their turns and doesn't move, but there's no advantage and no certain critical hit against them. Elves can fall for it; they never could before.",
      "Companions talk over breakfast when you slept in town, and by the fire when you slept in the wild, and not about the same first Fire Bolt every morning.",
      "A rogue's Stroke of Luck and a fighter's Second Wind can be kept for fights: there's a switch beside them on the sheet.",
      "A journey's long days are really days now. What costs you three days costs three days of bread, wages and weather.",
      "From playing Cora to the very top of the ladder (3 million gold, and a letter from a dead king): telling King Osmund now counts when you've told him, and he pays; a fishwife with work to give isn't also a priest looking for some; a companion says a spell's name once; and words that are *meant* are in italics now, not between stars."
    ]
  },
  {
    version: "1.55.0",
    title: "A Chair of One's Own",
    items: [
      "A land of your own. From level 5 there are three to be had: marshes that the crown has given away four times already, five villages in the hills that haven't agreed since the flood, and the best nine villages between here and the sea, for 60,000 gp. Whoever owns the Valley has that one for nothing.",
      "Each has a map, in the colors of the season, with its villages on it and everything that you've built.",
      "Love, order and grain are what matters. Grain comes in with the autumn and goes with the winter, order slips by itself, and love has to be earned. Three kinds of taxes, and people have a view of each.",
      "Every week somebody comes for a word with you: two women and one pig, a bridge troll with papers, twelve men in a hayloft, a dragon that wants a receipt. There are forty-five of them, each with three ways to answer, and none without a price. Some have a sequel. When something's nearly gone, that's who comes next, and it won't wait.",
      "Fifteen things to build, from a granary to a playhouse, and a statue of you that does nothing whatever.",
      "With enough people and enough built you're a baron or a baroness, and later a good deal more. Six new deeds. The land counts among your riches, and has its place in the last chapter.",
      "With trouble at several of your businesses you can see to all of it with one button, and the ones that need you stand at the top of the list.",
      "Beasts with a name: what's paid for one goes by how bad it is, also for a hero of the highest level. And Auntie Dusk lifts her head now, and not its."
    ]
  },
  {
    version: "1.54.0",
    title: "Beasts With a Name",
    items: [
      "Beasts with a name. The Journal has a board under Places with notices for five of them at a time, out of nineteen: an owlbear that knocks, a wyvern that steals bells, a hydra that people will keep helping, and, at the very end, the one that comes when the barns are full. Each is a creature of the book that has grown old, and there's money on it.",
      "First you find out what it eats, what it minds and where it sleeps. Whoever knows what it minds takes away what makes it worse than its kind.",
      "Then come the days on its trail. Follow the tracks, wait by the water, climb up and look, lay out bait. A bad day lets it know that it's hunted, and then it may come to you, by night, on ground that it has chosen.",
      "Get there unseen and the ground is yours: a pit, nets, something in its food, a place out of the wind, or a barrier across its way home. At half its strength it breaks away and leaves a trail of blood, and in its lair it stays and fights.",
      "Afterward you choose whether it's made into something, sold whole, or left where it lies. Something of it goes on your wall. Five new deeds.",
      "Paying for peace at somebody's door now makes peace, also when there's a market round the corner. The money used to go, and the grudge used to stay.",
      "One handshake closes one deal. \"I'll buy the harbor. Deal!\" also took a job hunting a mad doctor. And whoever you've just paid doesn't ask to see the money first any more.",
      "A road takes hours. Four roads in one night was a little quick.",
      "At the place of a dangerous job no roll is an ordinary one: DC 20, and 25 where the stakes are a dragon's. Somebody beat one at chess, for 400,000 gp, with a DC of 15.",
      "Wages for a fortnight are one line, and no longer fourteen."
    ]
  },
  {
    version: "1.53.0",
    title: "Quicker on Its Feet",
    items: [
      "Quicker on its feet: in a long campaign the screen was drawn in two seconds after every move, and now takes a fraction of one. A wizard's spell book, for one, was written out afresh fifteen hundred times for each look at it, also when nobody in the party was a wizard.",
      "An old score can end without blood. At the door of somebody who swore revenge you can put down a blood price, or only say that you're sorry, and mean it. Persuasion decides, and whoever says it badly has a fight on their hands.",
      "You can do it in words, too: \"I pay her the sum, and tell her again how sorry I am.\"",
      "Four new sorts of old places to explore: a theater where the leading man still waits for his review, a cathedral of wax, an observatory that found a star too many, and a ship that went into the ice forty years ago with its lanterns lit. Sixteen titles in all.",
      "The game master knows whether the one who hates you is a she or a he. Somebody's mother isn't called Rusk and \"he\" any more.",
      "When a venture has gone wrong and you find out why, you get back what was lost. For a while it was the whole stake, on top of what had already come home.",
      "A new deed: An Open Hand.",
      "The story keeps its own room on the screen. A long list of what the rules did used to lie on top of the words; now it sits below them, and each has its own slim scroll bar.",
      "On the long road, a night is broken once at most. Three shambling mounds could come to the fire, be beaten, and be followed by three more before anybody had slept.",
      "When something minds only half of what hits it, you're told which half: \"The mound resists fire, and takes half of that\", and no longer that it shrugs off the falling rock as well."
    ]
  },
  {
    version: "1.52.0",
    title: "The Long Road",
    items: [
      "Far places: twelve of them on a map in the Journal, days from any town. The Well at the World's Elbow, the Stair of Ten Thousand, the Hall With No Roof, the City That Went Away... Each asks a little of whoever comes, and gives something that can't be bought, sold or lost.",
      "Charms and blessings by the 2024 rules: a young hero may carry home a charm of vitality or of heroism. From level 11 it's a blessing, and it stays.",
      "Real traveling: choose the pace every morning, 18, 24 or 30 miles a day, and find the way by Survival against the country. Mountains and marshes let nobody hurry.",
      "The sky matters on the road: rain and fog slow you down, a storm halves the day, and out in killing cold or heat everybody makes a Constitution save.",
      "Food matters, too: a ration each a night, and whoever is best at Survival looks for more when the packs get light.",
      "Twenty-four things that can happen on the way: an inn that isn't on the map, a toll collector with thirty archers and a ledger, a bear who has found the bacon, a star too many in the Plow.",
      "And sometimes somebody's waiting there. If you saw them first, you can let them go by. You can also talk, throw them the food, or fight.",
      "Three new deeds: Over the Hills, Something That Can't Be Sold and Worn-Out Boots.",
      "Over the sea you can sell your cargo anywhere on the island. The brothers who are casting the great bell buy your copper up at the monastery, at the price of the day.",
      "When a lot had happened since the game master last spoke, the notes could lie right across the story. Now they keep to their own corner, with the newest in sight."
    ]
  },
  {
    version: "1.51.0",
    title: "What Cora Found",
    items: [
      "Overseas, \"the harbor\" is the harbor you're in. Whoever had a look around a foreign port could find that their own ship wouldn't sell her cargo to anybody, or sail.",
      "A ship bought with a handshake is a ship. If somebody on the quay sells you the Seafarer's Promise, she lies there with her name on her, a mate aboard, and in her hold whatever cargo was thrown in.",
      "Whoever sells a galley for 500 gold is up to something, and the harbor master says so.",
      "Sell your cargo in words: \"I sell the brothers my copper.\" It's weighed and paid at the price of the day. And the buyers know that price now: one of them offered 1,500 gold for 43,000 gold's worth of copper, and your own wizard called it fair.",
      "Bring Down the Bell is paid when the bell is on the ground and silent. For a while it said that the bell founder had to be. Two more jobs had the same mistake in them.",
      "\"She's mine!\" doesn't found a mine called She's Mine any more."
    ]
  },
  {
    version: "1.50.0",
    title: "The Other Trade",
    items: [
      "The other trade: every town has a few houses that somebody might like to visit after dark. The Journal lists three of them a week, with whose they are and what they're worth.",
      "Twelve houses, from the Widow Marchbanks's to the Counting House in Eel Lane, and 24 things that can be in the way, each with three ways past it: two dogs called Duchess and Knife, a peacock that's awake, stairs that creak, a child who asks if you're a burglar, a lock that asks whose house this is.",
      "Look a house over by day, and whatever you've learned of is easier at night. Go in, get past the wall, the yard, the house, the lock and the way out, or slip out early with what you have.",
      "Every failed roll makes noise. At the third alarm they've seen you: run (it's a chase), fight the watch, or hold out both hands.",
      "Then there's a judge, with a fine or some days in jail. Pay, serve, argue, or be gone in the morning.",
      "What you've stolen goes to a fence, for half. After three good nights there may be a chalk mark on your door: the thieves' guild has an empty chair.",
      "Working the crowd: somebody else's purse, once a day, if your fingers are light enough.",
      "Towns remember. The more you take, the harder they look, and they calm down by one a week. The game master lets you feel it.",
      "It's nobody's duty. If your hero is an honest one, the houses stay where they are. Paladins and clerics who travel with you lose some of their loyalty over a burglary, and a talking weapon may have something to say about it, too.",
      "Four new deeds: Light Fingers, Like a Ghost, The Empty Chair and Gone in the Morning.",
      "The Journal is sorted now: World, In town, People, Money, Places, Your table, Story and Foes, each with a button at the top that takes you there.",
      "A job is paid when it's done. Once, a mayor thanked the hero for a job well done, reached into his desk and counted out 500 gold pieces of the 8,000 he had promised, as if it had been a bit of news.",
      "A \"treasure map\" that the story hands you, of nowhere in particular, unfolds into a real one that you can dig with.",
      "Offers name whoever makes them, also somebody you've met only just now. And nobody suggests asking Anselm Grey about meeting Anselm Grey.",
      "The place at the top of the screen is a place again, and not the person you went to see."
    ]
  },
  {
    version: "1.49.0",
    title: "A Ship of Your Own",
    items: [
      "A ship of your own! In any harbor you can buy one at the Player's Handbook's price: a keelboat, a sailing ship, a longship, a warship, a galley or an airship. Give her a name, and meet your first mate.",
      "A sea chart with nine ports, each with its own look, its own talk on the quay, and its own wants. Vashti will give a lot for timber, as nothing taller than a goat grows there. Kettle Bay is cheap, as nobody there has paid for it.",
      "Trade twelve kinds of cargo by the ton, from grain to silk, at the book's prices. Load what's cheap here and dear there, and sell it with a Persuasion check when you land.",
      "At sea the wind blows as it likes, and 24 things can happen: a storm, a derelict with the table laid for nine, a ship's bell in the fog that isn't yours, somebody in the biscuits, a wedding on deck, ice, singing, pirates. Each has two or three ways to go about it.",
      "Fights on your own deck, with the ballistas speaking first if she has any. Win against pirates, and what they had aboard is yours. Lose, and they take half the cargo.",
      "Ships have hit points and a damage threshold. She can be mended, she can be sold, and she can go down, with everything in her, and leave you on a beach with a mouth full of sand.",
      "The crew has a mood. Pay them, listen to them, give them three days ashore now and then, or meet the deputation.",
      "Your ship and her cargo count in your fortune, and she's in the last page when you end the tale. Three new deeds: Captain, Buy Low and A Friend in Every Port.",
      "The game master knows that you're at sea, and can't put you ashore by mistake."
    ]
  },
  {
    version: "1.48.0",
    title: "After Them!",
    items: [
      "After them! When a foe runs from a fight, you can run after them now, by the chase rules of the Dungeon Master's Guide. A card shows the two of you, the feet between you and what you can do each round.",
      "And when you run, somebody may come after you: 1 time in 3, and always when they hold a grudge. Get 200 feet ahead, hide, or turn and fight.",
      "You have breath for 3 Dashes and your Constitution modifier. After that each one takes a Constitution save, or it costs a level of exhaustion. It's the same for them, so a chase is won by whoever lasts.",
      "29 things in the way, in the streets and in the wild: a cart that backs out of a gateway, a funeral, a wild sow with six little ones, and geese. Each can be taken in two ways, or you go round and lose ground.",
      "Take a short cut, loose an arrow or a fire bolt on the run, shout “Stop, thief!”, send a companion round the other side, or get on your horse. Rogues and monks run three times their speed.",
      "Catch them and the fight goes on, with the wounds that they ran with. Lose them and they're gone, and they may remember you.",
      "Three new adventures, which makes twenty. The Night Mail (level 2): ninety miles, one night, and a pardon that has to be there by sunrise. The Troll's Advocate (level 6): you're defending a very polite troll who says that he did it. A Vacancy in Hell (level 13): you've inherited a duchy, and the last duke can't have died.",
      "Two new deeds: Long Legs and Clean Away.",
      "Changed: settling an old score is worth a milestone only when it's an old one. Running somebody down on the same day doesn't count as that."
    ]
  },
  {
    version: "1.47.0",
    title: "Somebody to Go With",
    items: [
      "The people with you: every companion has a Loyalty score now, by the Dungeon Master's Guide. It starts at half the highest Charisma in the party and never goes above it. Stand by them and it rises. Run while they're on the ground, or let them wait for weeks, and it falls. At 0, they go.",
      "Sixteen stories that companions don't tell at first. On some evenings, when you take a long rest, one of them says a little more by the fire: a bell that nobody rang, eleven stolen pages, a wedding with sugar birds, a red wolf with a white foot.",
      "The third time, they ask you to come along to a place. Go there together, and there are three ways to go about it: they do it with your help, you do it, or it costs money. One try, two endings, and when it ends well they learn a new feat.",
      "The game master knows what they've told you, and no more: what they still keep to themselves, the storyteller keeps as well.",
      "Weapons with a mind of their own (the sentient magic items of the rules). The last chest of an old place, or one from a treasure map, sometimes holds one: a weapon of the kind that you fight with, with a name, a way of talking and something that it wants.",
      "It watches what you do. Please it, and its magic grows, to +2 from level 5 and +3 from level 11. Cross it, and it takes a Charisma save to be forgiven, or it's plain steel until you've made it up to it. Its card in the Journal says what it likes.",
      "And you can talk to it: write to it on its card, and it answers in its own voice.",
      "Both are part of the last page now, when you end the tale.",
      "Fixed: checks that the game rolls by itself (at the dice table, at feasts, at old devices, over prices, in downtime) forgot some rules. Exhaustion, being poisoned or frightened, loud armor, a halfling's Luck and a rogue's Reliable Talent count there too now."
    ]
  },
  {
    version: "1.46.0",
    title: "Somebody Remembers You",
    items: [
      "Somebody remembers you: when a leader or a named enemy gets away from you, or you run from them, they may make it personal. A new card in the Journal shows who it is, what they've learned and what they've done since.",
      "They learn from how you fight. Burn them, and next time they wear a charm against fire. Hit them too easily, and they've bought better armor. Charm them, and they've had their will hardened. Others put poison on their blade, or stop letting you surprise them.",
      "They keep busy between meetings: hiring men, putting a price on your head, buying drinks for everybody who ever saw you fight, having a magic weapon made with your name on it, and writing you letters. And one day they're on the road, waiting.",
      "You don't have to wait for them. Ask around in town where they are (Investigation, Persuasion or Intimidation, DC 13, once a day), go there, and call them out. Sometimes they write and tell you themselves.",
      "It ends when you end it: with the sword, by handing them over, or by talking it out in the fight. Whoever is only locked up may be out again after a month. Whoever you kill may have a sister.",
      "Settling an old score is a milestone, and there's a deed for it: An Old Score.",
      "If your nemesis kills your hero, the story says so by name, and whoever comes after inherits the quarrel.",
      "The game master is told who they are and what they've done, so that they turn up in talk and rumors, too.",
      "Fixed: a named enemy who came back sometimes had a new name in the fight.",
      "1.45.0 (Riddles and Maps) comes in the same update: its list is below this one."
    ]
  },
  {
    version: "1.45.0",
    title: "Riddles and Maps",
    items: [
      "Devices in the old places. One chest or two in every dungeon are held shut by something you solve yourself, with your own head: a stone face with a riddle, six levers, four dials, a pair of scales, four statues, or a floor of signs. Thirty-six riddles, all made for this game.",
      "Your hero can study a device once for a hint, or take a hammer to it. Too many mistakes, or a blow that doesn't break it, and its trap goes off. Then it sets itself anew, and it isn't the same as before. Knock works too, and whoever solves one unaided gets Heroic Inspiration.",
      "A riddle can also be answered in the story, in your own words.",
      "Treasure maps. Now and then there's an old map under the gold in a chest, or somebody at the dice table pays with one. It's drawn for you, with landmarks and clues in the margin, and exactly one square fits all of them. Go there and dig: three holes are a day's work.",
      "The Game Master describes the devices and the country on the map, and leaves the solving to you.",
      "Three new deeds: Riddle Me This, A Mind Like Clockwork, and X Marks the Spot."
    ]
  },
  {
    version: "1.44.0",
    title: "An Evening in Town",
    items: [
      "An evening in town. A new panel in the Journal shows what there is to do: today's feast, the dice table and the fighting pit. Wait for the evening lets the day go by until the lamps are lit.",
      "Bones, a dice game for real money. Three dice each, then one at a time, nearest to 21 without going over. Twelve regulars take turns at the table, each with a purse, a temper and something that gives them away. Read their face (Insight), raise and stare them down (Deception), or turn a die when nobody's looking (Sleight of Hand). Get caught cheating, and no table will have you for a week. And not everybody's dice are honest.",
      "The fighting pit. Twenty names on a board, from the baker's boy to Thunder-on-the-Water. One bout an evening, for a purse and whatever you bet on yourself, and nobody dies in it: if you go down, you lose the bet and nothing else. Bring friends, and the other side brings friends too. Whoever beats the last name is the champion, and has a challenger every week.",
      "Eighteen feasts a year, one every twenty days, in every town: Lantern Night, Fools' Market, the Blessing of the Beasts, the Wizards' Apology and more. Each has two contests of three rounds against three others, for a prize and a keepsake. Every skill in the book has its day twice a year.",
      "The Game Master knows what day it is, who's fighting in the pit, and who its champion is. When you write that you want to play dice or look for a fight, the game shows you the table or the board, and nobody makes up who won.",
      "Seven new deeds, for the pit, the dice, the feasts and the old places. And a battle background for the pit, with a crowd in it.",
      "Fixed: after money has been won or lost in town, the last scene can't be taken back to undo it."
    ]
  },
  {
    version: "1.43.0",
    title: "Old Places",
    items: [
      "Old places to explore. Your Journal now lists dungeons that people speak of: crypts, mines, sunken shrines, a wizard's tower, a robbers' warren, a hollow under a hill, a dragon's cave and more, forty of them, each with its own rooms, dwellers and secrets.",
      "The game keeps the map, and draws it as you explore. Rooms stay where they are, a door that you've broken stays broken, and a place you leave is as you left it when you come back. Press a way on, press a room on the map, or say it in your own words.",
      "Locked and stuck doors, hidden passages, traps that sharp eyes see in time, and people who live down there: some asleep, some busy, some at your throat. Sneak past them, talk to them or fight them.",
      "At the heart of every old place is somebody who wants something. They speak first. Win them over, or beat them: either is worth a milestone, and the best treasure is in their room.",
      "Moves in an old place are quicker to answer. Steps, doors and searches go by the book, so the Game Master doesn't have to think about them first.",
      "New heroes set out with the pack that the 2024 rules give their class: torches or a lantern, rope, food, oil and more. And if nobody carries a light, you're told so at the door of a dark place, not in the first fight.",
      "Fixed: meetings on quiet roads came in runs, on every journey or on none for a long while. Now it really is one in three."
    ]
  },
  {
    version: "1.42.0",
    title: "Taken Alive",
    items: [
      "Take them alive. By the 2024 rules a melee blow can knock a foe out instead of killing it, and now yours can: one tick under the fight's buttons, for the whole party. Whoever is knocked out lives, wakes within the hour, and can be questioned, tied up or handed over.",
      "Seven new notices with a face on them, from Black Tom Harker to Saint Barnaby Crumb. They pay half as much again for somebody alive, and there's more to each of them than the poster says.",
      "Languages. Your hero speaks Common and two more, chosen on the Party sheet; rogues know Thieves' Cant, druids Druidic, and rangers pick up others on the road. Runes in a tongue you don't know stay a riddle, until a friend, a scholar or a spell reads them.",
      "Under water: blows that don't stab are slow, no shot flies true, fire loses half its heat, and you can hold your breath only for so long. Creatures of the sea don't notice.",
      "How far you can jump now comes from your Strength, as the book has it. A gap within your reach needs no roll.",
      "After a fight the story begins with the foes: who lies dead, who is out cold, who ran and who gave up. It used to forget them now and then.",
      "Suggestions that make sense. No more advice to cast a spell you don't have, draw a bow you don't carry, question somebody who's dead or in another town, or bandage wounds you haven't got.",
      "Three new battlefields: the sea floor, with weed that sways and fish that don't care; a library; and the clouds."
    ]
  },
  {
    version: "1.41.0",
    title: "Endings",
    items: [
      "The end of the tale. When you feel your story is told, the Journal has a new button: End the tale. The Game Master writes the last page, out of everything that has happened: what became of you, of your companions, and of the people who loved or hated you. You can say what you'd wish for your hero. Nobody stops you from playing on afterward.",
      "Heroes go on. Keep a hero for another adventure and they stand in your Hero Library as they are now: level, gear, gold, feats, spells and all. Begin a new campaign with them, and its foes are matched to what they've become. Companions can go on to a tale of their own too.",
      "Make a book of it. Your campaign as one file to keep: a title page, the company with their portraits, chapters named after the places you were, the people you met, and the last page. The dice are folded away until you ask for them. It opens in any browser, prints well, and needs nothing else. It's in Settings, and beside the ending.",
      "Surprise me. One button makes a whole hero: a folk, a class, a past that suits it, a name, and a reason to be on the road. Change whatever you like, or press it again."
    ]
  },
  {
    version: "1.40.0",
    title: "The Open Road",
    items: [
      "Hired hands. In any town your Journal now shows three people looking for work: a sellsword, a tracker, a mendicant priest, a hedge wizard. They join you for 2 gp a day per level, fight at your side, draw their wage each morning, and leave the day your purse is empty. Made for heroes who travel alone.",
      "The road has something to show. One quiet journey in three now comes upon something: a girl who asks a toll of one good story, a gallows with a sign saying \"Back at noon\", a garden of glass flowers in the dunes. There are sixty of them, fitted to the land you're crossing, and none comes twice until you've seen them all.",
      "New beginnings. A campaign of your own no longer opens in the same tavern: there are forty-four situations to start in the middle of, some made for a class or a background. A cell with the door open for a thief, a marked essay from a dead teacher for a wizard. Don't like it? New opening draws another.",
      "Thirty new jobs, seventy-two in all. Milk a wyvern, find out why the bees have built a door, sit in for the second best swordsman in the province.",
      "Make your own background, by the 2024 rules: a lighthouse keeper, a gravedigger, a failed prophet. Name it, then choose three abilities, two skills, an origin feat and a tool.",
      "Buy your ability scores with 27 points when you make a hero, the third way the rule book gives besides the standard set and rolling.",
      "The Game Master hears the news. When a venture pays off, a creditor calls or a fever breaks out between two scenes, the next scene shows it, with the right sums. Before, somebody could pay you 2,100 gp and then ask how they might help you.",
      "The Game Master is told where the scene is, and to stay there unless you go somewhere. Small models liked to walk you off to places you hadn't asked for.",
      "Ambient sound knows more places: waves by the sea, birds in the woods, frogs in the marsh, a murmuring crowd in taverns and markets, a hammer in the smithy, temple bells, and drums under a fight. Switch it on in Settings."
    ]
  },
  {
    version: "1.39.0",
    title: "Traps, Poisons and Plagues",
    items: [
      "Five new adventures, seventeen in all. The Laughing Cure: a plague and a swindle in a shut port (level 2). The Seventh Course: a murder mystery at one banquet table, and you are the taster (4). The White Silence: a ship lost in the ice for forty years, with her lamps still lit (6). The City Under Glass: a race through a dead queen's eight traps (9). The Wyrm's Ledger: a dragon's bank has called in every loan in the country (11).",
      "Fourteen poisons. Serpent venom, assassin's blood, truth serum, wyvern and purple worm poison and the rest, at the book's prices and save DCs. Black markets sell them, and apothecaries do to those who know people. In a fight, coat your blade as a bonus action or blow a powder in a foe's face; in the story, slip one into a cup and the game rolls the save.",
      "Milk a monster. With a poisoner's kit you can take the venom of a wyvern, spider, scorpion or serpent you've killed: a Nature check, DC 20. Fail badly and you poison yourself.",
      "The book's eight traps. Poisoned darts, poisoned needles, hidden and spiked pits, falling nets, collapsing roofs, rolling stones and statues that breathe fire now have the 2024 saves and damage for your level. Evasion, Slow Fall, Feather Fall and resistances all count.",
      "Needles in locks. One locked chest in four now hides a poisoned needle. Look for traps before you open it.",
      "Three contagions. Cackle Fever, Sewer Plague and Sight Rot, as the book has them: caught in sewers, from rats' bites or bad water, showing days later, and fought off with saves, rest, ointment or Lesser Restoration.",
      "Weather that matters. Strong winds spoil arrows and throws, heavy rain and wind put out torches, and heavy rain and sandstorms make things hard to spot. Frozen and scorched lands have their own weather, and hours in killing cold or heat bring exhaustion.",
      "Savant wizards. Evokers, abjurers, diviners and illusionists get the free spells of their own school that the 2024 book gives them: two at level 3, and one with each new level of slots.",
      "Rings count in the story. A ring or cloak that resists fire, cold or poison now halves that damage outside fights too. Before, only what your ancestry gave you did."
    ]
  },
  {
    version: "1.38.0",
    title: "The Dragon's Share",
    items: [
      "Dragons' hoards. When the story shows you a nest full of gold, the gold is there. A thief goes home with what the bags hold; whoever slays the dragon gets the whole hoard, by the rules' own table, with magic items in it.",
      "And dragons count. Rob a nest and leave its owner alive, and within a few days there are wings over the roofs. You can pay, bargain, hide or fight. If the dragon falls, the rest of its hoard waits for you where you found it.",
      "\"A red dragon\" is now as old as makes sense for your party. High-level heroes used to meet a young one every time.",
      "Five class features from the 2024 book that were missing. Paladins have Find Steed ready from level 5, once a day without a slot. Druids call an animal companion with a use of Wild Shape. Monks fall softly from level 4 and run up walls and across water from level 9. Rogues know Thieves' Cant.",
      "Treasure hunts end when the treasure is in your bag: \"Investigate the wreck\" no longer stays in the quest log for weeks.",
      "Asking somebody what they've seen or heard takes no Persuasion roll any more.",
      "Fixed: a companion who was polymorphed before a fight stood there and did nothing in it."
    ]
  },
  {
    version: "1.37.0",
    title: "Borrowed Shapes",
    items: [
      "Polymorph on your own side. In a fight there is a button for each beast worth being: a friend, or you, becomes a giant ape at level 7 or a tyrannosaurus rex at 8, with the beast's armor, its attacks, and all its hit points on top of your own. When those are gone the spell is over. Turning a foe into a sheep works as before.",
      "Shapechange, True Polymorph and Animal Shapes work in fights too. Shapechange makes you any creature you have met, up to your own level: fight one dragon, and from then on you can be one, breath and all, and still cast your spells.",
      "In the story: \"I polymorph Brom into an elephant\", \"I turn into a rat and slip under the door\". The shape lasts up to an hour, while the caster concentrates. The Game Master knows what such a body can do, and that it can't speak.",
      "Take back is a real undo now. It puts back coins, quests, businesses, debts, days and people's feelings, along with the story. Only what the dice have decided stands: a roll, a fight, a wound. The button says why when it can't.",
      "A chest you leave half full is still there when you come back, up to a month later. Before, finding a second treasure anywhere made the game forget the first.",
      "Fewer needless dice: a boat at the docks, a room at the inn or a smith in town are found without a roll, and so is what's in a chest you've already opened.",
      "Fixed: a caster with the Weapon Master feat (wizard, sorcerer, warlock, druid or bard) couldn't open their campaign at all.",
      "Fixed: \"I put 30,000 gold into The Flying Barrel, if I may\" took the gold and gave you no stake. A polite word is no condition any more, and the name of the plan is enough.",
      "Fixed: loading salt onto your barges took gold out of a chest across the town.",
      "Fixed: the Game Master put his own words between quotation marks now and then, as if somebody had said them.",
      "Fixed: \"I hug Eli, buy a long rope and two lanterns, and walk on\" bought nothing."
    ]
  },
  {
    version: "1.36.0",
    title: "Fur and Feather",
    items: [
      "Druids can be any beast in the book: 83 of them, where there were 18. Rats, cats, owls, warhorses, giant octopuses, and for the Circle of the Moon a tyrannosaurus in the end. You know four shapes, six from level 4 and eight from level 8, and may swap one after each long rest.",
      "Wild Shape in the story. \"I turn into a rat and slip under the door\", \"I become a hawk and circle over the camp\". It costs a use and lasts half your level in hours. Your body is the beast's (a rat is no wrestler, a hawk sees everything), your wits are your own, and you can still talk, which startles people.",
      "Or press Take a beast's shape on your class card, and Back to your own shape when you've seen enough. If a fight breaks out while you're a wolf, you fight as a wolf.",
      "In a fight each of your fighting shapes has a button of its own, up to four, instead of only one.",
      "Beasts fight more as the book has them: claws differ from teeth, crocodiles hold on to what they bite, and a boar, warhorse or rhinoceros does its worst with the first hit, after a run-up.",
      "Fixed: a triceratops, a boar and a pteranodon had the wrong numbers.",
      "Fixed: \"She offers you 3,000 gold if the book stays where it is\" was taken for an offer for the old papers in your pack.",
      "Fixed: looking at a chest from across the room, or counting it, opened it. Now you have to open it, or look inside."
    ]
  },
  {
    version: "1.35.0",
    title: "On Your Word",
    items: [
      "Money on your word. \"Lend me 300 gold for a week\", or \"Half the price now, and you get first pick when the silk is here\": you get the coins, and it goes on the books with a name and a day beside it.",
      "What you owe is in the Journal under Fortune, with a button to pay it back early. Paying in the story works too, and so does bringing them the goods. When your own load of silk comes in, whoever paid for it up front takes theirs first.",
      "On the day, they come for it. If the purse is too small, the rest grows by a tenth, they like you less, and before long you meet somebody who collects debts for a living. There are five of those, and one brings a folding chair.",
      "Your word is worth more as you level: about 20 gp at the start, 25,000 at the end. Nobody lends twice before they've seen the first money back, and begging brings no more than news does.",
      "Fixed: a fight could start with an \"Opponent\" who wasn't there, because a trap had \"nothing left to shoot\".",
      "Fixed: after a fight beside an open chest the story could pocket \"the treasure\", and you got another sum while the chest stayed full.",
      "Fixed: ten silver coins on a fallen bandit could be counted as a hoard.",
      "Traps you've disarmed stay disarmed. Opening the chest afterward takes no roll.",
      "Go to sleep in your own inn and you wake up in your own inn, in the morning. \"I go home to sleep\" is a night's rest now, and \"not tonight\" no longer makes it evening.",
      "\"Investigate the wreck\" is done when you've looked into the wreck. Suggestions no longer send you there every other move either: the one you haven't seen for longest comes first.",
      "Gems and jewels count toward your fortune.",
      "The one who names a price for your things is the one who buys them, also when you've only just met. And two people called Voss are two people: a yes to one is no longer a job with the other.",
      "\"You get it when I've seen it, and not before\" now means that nothing is paid yet, if the dice agree.",
      "When somebody has a story to tell, the GM is told to tell it: who did what, and where. \"He begins to share the tale\" is no tale."
    ]
  },
  {
    version: "1.34.0",
    title: "Every feat in the book",
    items: [
      "Treasure you can really take. Open a chest the story has shown you and the game settles what's in it, by your level: so much gold, gems, now and then a magic item. A card beside the story shows it. Take one thing, or all of it, or just say \"I put everything in my bag\". Cora's bag stayed empty after a whole chamber of it; yours won't.",
      "Every feat of the 2024 rules is in, 70 in all. New: Shadow-Touched, Ritual Caster, Telekinetic, Telepathic, Weapon Master and Mounted Combatant.",
      "Six more epic boons from level 19: Dimensional Travel, Energy Resistance, Fate, Spell Recall, the Night Spirit and Truesight. Recovery, Fortitude and Speed have their second halves now too.",
      "Feats have a card of their own on the Party tab: what each does, what's left of it today, and what it leaves you to choose. Magic Initiate finally lets you pick your own two cantrips and spell, and its magic works in the story as well as in fights.",
      "Older feats do all they should. Sentinel strikes at a foe that hits your friend (it never did). A Healer works in the middle of a fight. Lucky can spoil a foe's attack. A Grappler punches and grabs. Polearms meet whoever comes at you. A shield takes a dragon's breath. An Alert hero can trade places in the order with a friend.",
      "By the book now: many feats ask for a 13 in an ability, and a crossbow is good for one shot an action until you take Crossbow Expert.",
      "When foes break and run from the front line, everyone standing there gets a swing at them.",
      "New fighting styles: Thrown Weapon Fighting, Blessed Warrior for paladins and Druidic Warrior for rangers.",
      "Shops for magic sell real magic. The GM knows what's on the shelf this week, what each thing does and what it costs, so nobody sells you an amulet that does nothing for every coin you have. If you bought an \"amulet of protection\" or a \"cloak of shadows\" in an older version, it works from today.",
      "Something laid on the counter with a price on it isn't in your pack until you've paid.",
      "A share in somebody else's business counts now. Buy one in the story (\"One share in the Silver Vein, please, and I want it in writing\") and it's on your books and pays you every week what they said it would. Shares you bought in the last few days of the game are found again.",
      "Fixed: money you put into somebody's plan could come back into your purse on top of what you had. And when you're in two people's plans already, whoever has a third says so and hands your gold back.",
      "Fixed: mentioning your own theater while you were buying something else could get you a second theater.",
      "Asking what something costs, what's in the case or what's the matter no longer takes a Persuasion check. Haggling still does.",
      "Fixed: the first sentence of a scene could be cut when a shop had a word like \"Moonlit\" in its name, and then nobody knew who was speaking.",
      "Fixed: a sum the story told in words (\"he counts out five thousand gold pieces\") could reach your purse as a different sum.",
      "People no longer answer your question by asking you the same question.",
      "How to Play has a new part: Money and business."
    ]
  },
  {
    version: "1.33.0",
    title: "Everything in the treasury",
    items: [
      "Every magic item in the 2024 rules is in the game now: more than 250, where there were 145. Horns, rods, staffs of power and of the magi, figurines, ioun stones, flying swords, cursed armor. They turn up in hoards that suit your level.",
      "Things that call somebody: bags of tricks, figurines that become griffons and lions, elemental gems, a horn that brings warriors out of legend, a djinni in a ring, an efreeti in a bottle. They fight beside you with their own numbers.",
      "The mysterious deck. Say how many cards you'll draw, and take what comes: a wish, a keep, a knight who follows you for good, fifty rubies, or the loss of everything you own. Some of it really does change your hero for ever.",
      "Used between fights, with a button under Magic items: plant a bean and see what comes up, tear a patch off a robe of useful items, build a golem from its manual (a caster, a lot of gold and weeks of work), or cast a spell into a ring for later.",
      "Items cast their spells in the story too, with their own charges and save DC, even for heroes with no magic. Find them on the Magic list, or just say it: \"I gaze into the crystal ball\".",
      "Swords with a will of their own: one that dances by itself, one that guards instead of striking, one that takes lives, one that wakes the whole party, and one with a wish in it.",
      "A few items are cursed, and you only find out once you're attuned. Remove Curse frees you: a caster's, or the temple's for 300 gp.",
      "Magic arrows and bolts are spent when they hit, and there are arrows made to slay one kind of creature.",
      "Items you already had follow the 2024 rules now: the staffs of fire, frost and healing cast more, winged boots fly in a fight, a periapt of health heals, a robe of stars throws its stars, and charges come back for every night that passes."
    ]
  },
  {
    version: "1.32.0",
    title: "The rest of the spellbook",
    items: [
      "The rest of the 2024 spellbook: 93 spells that were missing. Among them are True Strike, Shillelagh, Dragon's Breath, Dispel Magic, Animate Dead, Conjure Elemental, Summon Dragon, Earthquake, Storm of Vengeance and Raise Dead.",
      "Summoned creatures fight on your side for as long as you hold the spell. A steed or the dead you raise beforehand join every fight until they fall.",
      "A cleric, a bard, a paladin or a druid of high enough level can call a dead friend back: Raise Dead, Reincarnate, Resurrection and True Resurrection.",
      "Spells that use up something costly now do: a diamond, ruby dust, incense. The Magic window shows the price.",
      "Stoneskin, Protection from Energy and Fire Shield didn't protect anybody in a fight. Now they halve damage as they should.",
      "Asking what you'd get for your money no longer takes the money. \"5,000 is a lot for candles. What do I get for it?\" is only a question.",
      "\"I only asked, give me back my gold\" gives it back. It used to put a second purse into the same plan.",
      "The fight log says which spell was cast when the spell does no damage."
    ]
  },
  {
    version: "1.31.0",
    title: "Everything in the shop",
    items: [
      "132 more goods from the 2024 equipment chapter: every simple and martial weapon (pistols and muskets too), packs that unpack themselves, all the tools, clothes, books, cages, spyglasses, and horses, carts and ships at the stables.",
      "Gear is good for something. Use a costume, a magnifying glass, perfume or a climber's kit in a move and you roll with advantage; the right book or a map adds 5, and a portable ram 4.",
      "New things to do in a fight: throw a net, throw oil (the next fire burns for 5 more), spill ball bearings under the front line, or poison your blade as a bonus action.",
      "Every trade makes what the 2024 rules list for its tools, from nets and tents to pistols and spyglasses.",
      "\"I buy four jars of saffron\" now costs what the market asks. Before, the storyteller could let them go for 5 gp apiece and buy them back for 75. The same goes for selling goods by the bale.",
      "Asking \"what would you give me for these?\" sells nothing until you say yes.",
      "Nobody pays 5,000 gp any more for the news that a goat knocked over a fruit stall. What a secret is worth depends on your level, and there's only so much of it in a day.",
      "Whoever hires you keeps the pay until the job is done, unless they say it's in advance.",
      "No means no. Turn somebody down or say goodbye, and you aren't marched off to the watch house all the same; the quest that came with them is gone too.",
      "Read a letter, a contract or a notice and you get to read its words, not just that it was read.",
      "Rename any business you own: Journal, Businesses, Rename.",
      "Better ideas for the next move when the storyteller has none: go to the place of your new job, see to trouble at your own shop, find a bed in the evening.",
      "\"I walk back to town and look at the job board\" finds the real board, and a spice exchange or a cloth hall counts as a market.",
      "Haggling is noticed when you repeat their price first: \"42,000 is a bit much, I give you 36,000\".",
      "You no longer go hungry in your own house because its name has the word mine in it."
    ]
  },
  {
    version: "1.30.0",
    title: "The menagerie",
    items: [
      "212 new creatures, every one the 2024 rules give away: ancient dragons in ten colors, angels and devils, krakens, djinn, nagas, sphinxes, werebears, mephits, dinosaurs, sharks, and the goat. 329 in all, with their own numbers, tricks, and pictures on the map.",
      "They are found by their names. If the story says otyugh, you fight an otyugh. Attack a cat and it's a cat, not a bandit.",
      "Trouble on the road now comes from the land you are in: forest, hills, mountains, swamp, coast, sea, desert, snow, grassland, underground or town, by day or by night, and to the measure of your party.",
      "What you meet is doing something, and it isn't always after your blood. Some of it would rather have food, coin, or you gone. Unicorns, centaurs and silver dragons mean no harm unless you start it.",
      "Goblins, hobgoblins and bugbears are fey now, gnolls and sahuagin are fiends, and werewolves are monstrosities, as in the 2024 book: Hold Person has no grip on them.",
      "Elk, boars, rhinos and minotaurs knock you down when they charge.",
      "Trade rights, concessions and monopolies that you buy in the story are a business like any other, and pay every week.",
      "Being kind to an animal is an Animal Handling check. Talking softly isn't sneaking."
    ]
  },
  {
    version: "1.29.1",
    title: "Bought once",
    items: [
      "A business that you buy from the Journal's list in your own words is yours once. In 1.28 and 1.29 the next move could count it a second time; if that happened to you, the double is gone.",
      "Telling a story, a poem or a toast to a crowd, or walking out on a stage, is a Performance check, not Persuasion.",
      "Naming one of your places in a story that you tell doesn't take on the errand there any more."
    ]
  },
  {
    version: "1.29.0",
    title: "The 2024 monsters",
    items: [
      "The 2024 monsters. All the monsters that are in the 2024 rules now fight with their 2024 numbers: hit points, armor, blows, saving throws and breath. A lich has 315 hit points, a troll knits 15 a turn, a mage throws three bursts of magic after the fireball.",
      "Some hits now carry something more, and there is no saving throw against it: a spider's venom, a fire giant's flames, a wight's grave cold. Resistance halves just that part, and a critical hit doubles it.",
      "Wolves, bears and hill giants knock you down when they hit. A wyvern or an assassin leaves you poisoned until its next turn.",
      "Frost, poison gas and a cone of cold are held off with Constitution, not with quick feet.",
      "As in the 2024 book, a magic or silver sword gets no further than a plain one against a ghost or a specter, but gargoyles, golems and werewolves no longer halve your blows. A monk from level 6 can strike with force, and a warlock's pact blade picks the harm that bites deepest.",
      "Haggle in your own words. \"Make it eighteen thousand and we shake hands\" is now a Persuasion roll, and the more you ask, the harder it is. The same when you offer less than a seller wants.",
      "Finding the treasure finishes the treasure hunt. Quests that nobody has spoken of in a long while are no longer pushed at you as suggestions.",
      "No more Persuasion rolls for asking somebody to show you around."
    ]
  },
  {
    version: "1.28.0",
    title: "Spells for coin",
    items: [
      "A temple casts spells for you, at the 2024 prices: Cure Wounds, Lesser and Greater Restoration, Aid, Death Ward and Heroes' Feast. Look under \"Spells cast for you\" in the Market, or just say \"I pay the priest to cure the poison\".",
      "Nobody pays with money they haven't got. \"Fenwick has told me everything, and you can have 75,000 for the lease\" once emptied the whole purse. Now you hear that the deal isn't done, and what you have.",
      "Ask for your money back, and what's counted out on the table is yours again.",
      "The GM looks again at whether a job is done when the matter is settled, however often it had doubts before. Loose ends don't count.",
      "The rescue of the locked-up clerk belongs to the job it's part of, and is no longer a second quest.",
      "Captain Roz Tarn is at sea when she's at sea.",
      "\"I don't take bribes,\" you retort: that's for you to say. The GM no longer says it for you, and nobody throws your own question back at you."
    ]
  },
  {
    version: "1.27.6",
    title: "Behind the right door",
    items: [
      "Go to the right place and you find what's there: when your move touches the secret behind a job, the GM shows it. The real clerk, locked in his own office, is no longer an empty room.",
      "\"Handing you a pouch of 500 gold pieces\" puts 500 gold in your purse, also when nobody wrote it down. And a job the story has already paid for isn't paid a second time.",
      "Have your jewels valued: gems and works of art have the prices of the 2024 treasure tables, and a jeweler names a sum.",
      "Dig up the chest and the treasure hunt is over, even if it began a minute ago.",
      "The Mint, a bank, a shipyard, a lighthouse: more places can be bought in the story and earn for you. At a place of your own there's always somebody to do business with.",
      "When you hide and wait, the GM doesn't follow the stranger inside for you, and doesn't put new words in your mouth in the middle of a talk. A price that you named yourself can be agreed on.",
      "\"After hours\", \"tonight\" and \"under cover of darkness\" move the clock."
    ]
  },
  {
    version: "1.27.5",
    title: "Wait and see",
    items: [
      "\"I hide between the bales and wait to see who comes\" shows you who comes, and then it's your move. The GM used to jump out, ask the questions, chase the burglar off and finish the night for you.",
      "\"Tell me who paid you\" counts as a question, and gets a name for an answer.",
      "\"Roz, fill the hold with silk for 5,000, and Tam loads salt for 1,600\" sends off both cargoes.",
      "Trouble at one of your businesses is over when the story settles it, and an owner can look into it down a mine too.",
      "Small quests end when they should: with a confession, or when you've met the person you were to meet. Going to see somebody no longer counts toward the next level, and what you just finished doesn't start over.",
      "The ideas under the story make more sense: \"Investigate the boulder\", \"Go and see the Magistrate\", and people keep their whole name."
    ]
  },
  {
    version: "1.27.4",
    title: "Big money",
    items: [
      "\"I count out 12,000 gold\" takes 12,000 gold out of your purse. With the comma in it, the game used to take nothing at all, and big rewards could get lost the same way. \"Twelve thousand\" works too.",
      "The pay for a job counted into your hand is no longer taken away again, and a note slipped into your hand no longer comes with 800 gold.",
      "The GM knows what the businesses for sale really cost, also when you ask by name or from out of town. Buy one for less, and it keeps its own name and earns to match.",
      "The GM knows which quests you have finished, so nobody sends you to look into them again. A grateful client, a meeting that has taken place and \"Help Isolde\" now end their quest.",
      "What you say has been heard: nobody opens the door and asks what brings you here when you've just told them.",
      "\"I go home and sleep\" takes you to your own house. \"I sleep, and next morning I ...\" makes it next morning.",
      "Nobody suggests checking Grim for traps anymore."
    ]
  },
  {
    version: "1.27.3",
    title: "He or she",
    items: [
      "Captain Roz Tarn stays a woman. The GM remembers who is a he and who is a she, also for the people the story made up.",
      "Nobody with work on the notice board shares a name with somebody who has a business. \"Fenwick\" is one man now.",
      "What sits on the egg can lay one: a cockatrice, a griffon, a wyvern or a roc, and no longer a giant ape.",
      "\"I spend four weeks minding my businesses\" takes four weeks.",
      "Checking a chest for traps is Investigation. Taking the trap apart is still Sleight of Hand.",
      "Thieves' tools by the 2024 rules: with training in both the tools and Sleight of Hand you have advantage on locks and traps, criminals and wayfarers know the tools too, and the game tells you when yours are missing."
    ]
  },
  {
    version: "1.27.2",
    title: "Many hands",
    items: [
      "Now and then the story model slipped into Chinese in the middle of a scene. The scene now stops before that, or is told again.",
      "Help helps: six strong men with ropes, or a crowbar in the right place, give you advantage when there's something heavy to move. \"I hire six men for 30 gold\" pays them.",
      "Dig up the chest, count the coins, and the treasure hunt is over. A trade quest ends when your cargo has been sold.",
      "\"Next morning I go back to his shop\" always means a night has passed.",
      "What you found stays with you until you say where you take it. The GM no longer carries it off to somebody.",
      "Looking for loose boards is Investigation, and a plain question needs no roll, whoever you ask.",
      "\"Tam, load my barges again!\" works, whatever else you said before it.",
      "Lightly Armored can be taken by heroes who only lack the shield, as in the 2024 rules."
    ]
  },
  {
    version: "1.27.1",
    title: "Keep the scroll",
    items: [
      "\"Sold, the coins and the jewelry! But not the scroll\" keeps the scroll, and the money for the rest stays in your purse.",
      "Buyers know what your things are worth: a rare scroll no longer goes for the price of a coat. Spell scrolls can be sold in the Market too, at the 2024 prices.",
      "The people in the jobs have names. Jem Tully owes the forty gold, and Gaffer Pike and Dunn Hollis are the two farmers with the ditch.",
      "Creep up on somebody, and they haven't noticed you when the fight starts.",
      "Following tracks is Survival, as in the 2024 rules. Asking for quiet isn't Stealth.",
      "Somebody offers you a job? \"Take the job\" is one of the ideas.",
      "Asking where somebody is doesn't take you there.",
      "\"1,500 gold of salt on my barges, Tam!\" loads the barges. And you don't carry six barges in your backpack any more."
    ]
  },
  {
    version: "1.27.0",
    title: "Your own cargo",
    items: [
      "Own the barges, the ship or the fleet, and they carry cargo of your own: buy the salt, wait two weeks, and keep all of the profit. It's in the Journal under Fortune, or say it: I load my barges with salt for 1,500 gold. It doesn't count toward your two ventures.",
      "The man behind it all fights under his own name, and like the foe the job is about. Before, Kellen the false tax collector was \"Bandit\", fell over in one blow, and then talked on.",
      "A job that hung on the notice board in the last two weeks can still be taken, if you ask for it by name. Ask about a tax collector, and the GM knows which job that is.",
      "The sun no longer rises in the afternoon.",
      "The GM doesn't walk you off to the river when all you said was yes.",
      "An answer isn't lost any more when the GM sums up your question first.",
      "\"I say the name and watch his face\" is Insight. A plain question to somebody needs no roll, in quotes or out of them.",
      "Pick a pocket and fail, and there's nothing to look at under the lamp afterward.",
      "Something to read in your hands? \"Read the letter\" is one of the ideas."
    ]
  },
  {
    version: "1.26.9",
    title: "Six barges",
    items: [
      "Haggle over a business and it's yours at the price you shook on. Before, the barge man took the gold, and there were no barges. If that happened to you lately, the next thing you do puts it right.",
      "Your own inn has trouble? Go there and ask, or search the cellar: that's taking it on, pay included, and the GM knows what is behind it. No button needed.",
      "\"I spend a week at the brewery and learn how to brew beer\" is a week of lessons, at 25 gp a week. So are smithing, cooking, herbs and the other trades.",
      "You're paid by the one who hired you, when they're there and have what they asked for. Copying the baker's recipe through a window at night isn't handing it over.",
      "Somebody's house in town is in town, and a deal down at the river still counts.",
      "Saying that Runa would pay 750 doesn't make the wizard your friend: how she feels about you is what counts.",
      "\"A thousand it is. Deal!\" sells what was on the table, and the offer says who made it."
    ]
  },
  {
    version: "1.26.8",
    title: "The next morning",
    items: [
      "\"In the morning I tell her\", \"After breakfast we set off\": if it was evening, there has been a night, and you've slept it.",
      "\"I say goodnight, go home and sleep\" is a night's sleep too, and so is \"After supper I go to bed\".",
      "If you own an inn, you sleep there for free.",
      "Telling whoever hired you that it's over needs no roll: they're glad to hear it.",
      "What somebody says is no longer cut out of a scene because you asked something right after it."
    ]
  },
  {
    version: "1.26.7",
    title: "Say it plainly",
    items: [
      "Bringing somebody hard news is Persuasion. It's Intimidation when you threaten them.",
      "The GM stops where you would press somebody for more, and no longer asks it for you.",
      "Scenes end on what happened, without \"you feel a sense of accomplishment\" after it.",
      "\"Cistern under market\" and \"the cistern under the market\" are one place, so the job there knows you've arrived.",
      "\"Try the door\" is only suggested for a door worth trying."
    ]
  },
  {
    version: "1.26.6",
    title: "Straight to business",
    items: [
      "\"I go back to the Grand Bazaar, find Yasmira Dove and put 400 gold in her caravan\" does all of it in one move. Before, you had to be in town first.",
      "A job is paid once. Hand the chest over with a flourish a second time, and you get the applause but not another 500 gold.",
      "Quests have names. One of them was called \",\".",
      "\"Ornate key: 1\" in your pack is an ornate key, and not a second thing beside it."
    ]
  },
  {
    version: "1.26.5",
    title: "A third each",
    items: [
      "\"I take the ancient coins and the ornate key out of the box\" puts both in your pack, and old, strange or tarnished coins are counted like any others.",
      "Promise your companions a share, \"a third each\" or \"half for you\", and the game counts it out: what was in the chest, and how much of it is yours.",
      "People with the same surname are two people, and a stone lid is no longer mistaken for your friend Garrick Stone.",
      "\"Confront Ral\" is done once you've had it out with him."
    ]
  },
  {
    version: "1.26.4",
    title: "Quick again",
    items: [
      "In a long campaign, moves had grown slow: the GM was asking for more memory than the graphics card had free, and wrote at a third of its speed. The game now keeps a long story inside what's quick, watches how fast the GM writes, and goes back if more memory made things worse.",
      "A job is done when something in the scene shows it. An outlaw who lets you pass is still there.",
      "Nobody pays you from the other side of town because you said their name.",
      "Ask what's for sale or who's looking for money on your way into town, and you hear of it when you get there."
    ]
  },
  {
    version: "1.26.3",
    title: "Paid is paid",
    items: [
      "Pay a debt in full and it's settled: no roll, no new conditions, and they put it in writing. The game remembers what somebody owes for days, and paying more than that settles it too.",
      "Whoever you name is the one you're persuading. A friend standing by no longer lends you their good feelings.",
      "A few days off count every night: five days of rest take five steps off exhaustion, or off the shadow of death."
    ]
  },
  {
    version: "1.26.2",
    title: "Every deal counts",
    items: [
      "\"I buy the stall, I put 600 gold into the candles, and I take the job\" is three deals, and all three are written down. Before, only the first was, and the rest of the money was simply gone.",
      "If the story takes your coins for somebody's venture in words the game didn't catch, the money is a stake in it now, and comes back with the profits.",
      "Small chores get finished: \"Clean Up\" is ticked off when the scene says the sweeping is done."
    ]
  },
  {
    version: "1.26.1",
    title: "Better ideas, better jobs",
    items: [
      "Whoever hires you no longer gives the ending away. They tell you what they've seen, and finding out who's behind it is the job.",
      "If a job is about carrying something, it's in your pack when you take it: the sealed letter, the humming crate, the ring.",
      "What comes up while you're on a job belongs to that job, and doesn't start another quest beside it.",
      "Ask somebody a question, and you get their answer before the scene stops.",
      "\"I keep watch all evening\" takes the evening, and supper and bed after a long day is a night's sleep.",
      "Going to see somebody puts you where they are, and no longer in a place called \"Runa Skarsgate\".",
      "When the GM runs short of ideas for your next move, the game fills in with real ones: who has work here and what it is, whom to look for now you're at the spot, a rest when you're badly hurt. \"Take a moment to plan your next move\" is the last resort.",
      "Say what you need, or ask what it costs, and the trader names the real price: a rapier 25 gold, leather armor 10.",
      "Whoever is raised from the dead is told so: that they were dead, who brought them in, and what was sold.",
      "\"I'll sleep here tonight, if I may\" is a night's sleep.",
      "A healing potion offered at full health no longer writes \"regains 0 HP\"."
    ]
  },
  {
    version: "1.26.0",
    title: "The way back",
    items: [
      "A temple can raise the dead, by the 2024 rules: Raise Dead for 2,500 gold within ten days, Resurrection for 21,000 after that. In a town you can pay it for a friend, from the Party panel.",
      "If your own hero dies, their people carry them in and sell what they must of the businesses to pay for it. You wake in the temple two days later with 1 HP and −4 on every d20 roll, one less after each long rest. If there isn't enough, you're told the price, and somebody new takes up the story.",
      "Dying is told as dying, and nobody finishes a quest that way.",
      "The outlaw on the wanted notice is the one you fight, by her own name.",
      "When you take a job the story had already begun, that quest becomes the job, so there aren't two of them in your Journal.",
      "\"Would this be worth anything?\" gets you a price. The scene stops before the scroll changes hands: selling is yours to say."
    ]
  },
  {
    version: "1.25.5",
    title: "Said and done",
    items: [
      "\"I'll take the Red Annis job\" takes the job, and no longer sells your sword to the lord who made you an offer earlier. An offer is taken when you say so to the one who made it, or name the thing.",
      "Jobs are known by what they're about as well as by who gives them, and \"I'll take the job\" goes to whoever just told you of it.",
      "The scene ends where you went. The GM no longer walks you out of the market you came to, or off to the next place before you've said so.",
      "Shopping trips have shop prices: a rapier is 25 gold, wherever you said you'd buy it.",
      "A friend who sold you something a moment ago doesn't help you persuade a stranger."
    ]
  },
  {
    version: "1.25.4",
    title: "A fair price",
    items: [
      "An offer is for the thing you showed: the old rapier from the chest, not the one at your belt, and one of them, not every one you carry.",
      "\"Could you make it 1,000?\" \"Very well,\" says the lord, and counts it into your hand: now that is the sale, and the coins are in your purse.",
      "Walking over to the notice board at the bazaar is still being at the bazaar: the stalls, the job board and a day off stay open to you."
    ]
  },
  {
    version: "1.25.3",
    title: "Once is enough",
    items: [
      "Find a rapier in a chest and then say you take it, and you have one rapier, not two.",
      "What was sold in the story leaves your pack when you're paid for it.",
      "How you go about it decides the check: a lie is Deception, a threat Intimidation, a song Performance, and calming a horse Animal Handling."
    ]
  },
  {
    version: "1.25.2",
    title: "The whole scene",
    items: [
      "Scenes no longer lose their beginning and end when somebody in them says \"This is...\" or \"Here's...\". It happened now and then, and you saw only the middle.",
      "The GM stops writing where you would speak or agree to something. No more lines that appear and vanish again, and you wait less.",
      "A quest isn't finished by a scene that only shares a word with it."
    ]
  },
  {
    version: "1.25.1",
    title: "Looking for work",
    items: [
      "The GM knows the job board. Ask anybody for work, or look for whoever wants something done, and they tell you what the board says. Answer \"Yes, I'll do it\" and the job is yours.",
      "Nobody has to be persuaded to give you their own job, unless you want more money for it.",
      "A mystery you solved under another name is closed too, and nobody hires you for a ghost that's gone.",
      "Looking something over is Investigation, not Sleight of Hand."
    ]
  },
  {
    version: "1.25.0",
    title: "Made by hand",
    items: [
      "Make things yourself: Downtime has Make something. Arrows, armor, potions, lanterns, rope: half the shop price in material, and a day for every 10 gp it's worth, as in the 2024 rules. Big work carries on another time.",
      "Wizards, clerics and other casters can write spell scrolls of what they have ready.",
      "Learn a trade: eleven of them, taught by the week. Farmers, hermits, scribes and druids already know one, and artisans choose theirs.",
      "\"I spend the day carving arrows\" does just that, and friends who know the trade share the work.",
      "Say it and it's done: \"I put 200 gold into Yasmira's caravan\", \"I buy the inn\" and \"I'll take Hesper's job\" now go into your Journal, with the same rules as the buttons there."
    ]
  },
  {
    version: "1.24.0",
    title: "Room to spare",
    items: [
      "Up to three times quicker when the graphics card is busy: the model asks for less of its memory, and takes more only when a long story needs it.",
      "Settings says so when the model writes slowly because the card is short of memory.",
      "The GM decides faster that a move needs no dice.",
      "Nothing you buy in your own words is free: the shop price, or an everyday one, is named and paid."
    ]
  },
  {
    version: "1.23.0",
    title: "Try anything",
    items: [
      "In a fight you can now do whatever you think of. Write it down: throw sand in its eyes, kick the table over, cut the chandelier loose. The GM picks the check, you roll, and it blinds, trips, catches, scares or hurts them, or gives you cover.",
      "Talk your way out of a fight: \"Take 40 gold and walk away.\" By the 2024 rules that's DC 15 or more, at disadvantage, unless you make a good offer or are winning. They listen once.",
      "Meat for the wolves, coin for the hired blade: what you give away leaves your pack only if it works."
    ]
  },
  {
    version: "1.22.1",
    title: "When you say so",
    items: [
      "\"I find an inn and sleep\" is a real night's rest now: a room for 5 sp a head, full health, and a new day. \"I take a short rest\" works too.",
      "Ask what something is worth, and the scene stops at the offer. Nobody sells your things for you any more.",
      "\"I'd rather bribe it than fight it\" no longer starts the fight.",
      "A failed roll is a failure: the GM hears only how it went, and no longer hands you what you missed."
    ]
  },
  {
    version: "1.22.0",
    title: "Loose ends",
    items: [
      "Loose ends, at the top of the Journal: who owes you money, where there's trouble, which job or mystery is waiting and what you could buy. A click fills in the move or opens the right panel.",
      "Come face to face with whoever is behind a mystery, settle it with them, and the quest is done. Two quests about the same thing are done together, for one reward.",
      "Following footprints is Survival, and no journey: no more trouble on the road in somebody's cellar.",
      "A clue that doesn't fit the room you're in comes back to you as something you heard today.",
      "If the model stumbles over its words, the scene stops before that. What people say about you (\"if you agree to pay...\") is no longer cut out of their mouths.",
      "A forgotten quotation mark is put back, so you can see who is speaking."
    ]
  },
  {
    version: "1.21.1",
    title: "Your money",
    items: [
      "Your coins stay in your purse unless somebody takes them or you pay. Naming a sum (\"you hired me, for 140 gold!\") could cost you everything you had.",
      "When whoever hired you counts out your pay, the job is done, and reporting back takes no check.",
      "The GM knows who pays whom.",
      "How somebody feels about you counts when you speak to them, not when you only mention them.",
      "The suggested moves name somebody who could know more about your mystery."
    ]
  },
  {
    version: "1.21.0",
    title: "Quicker off the mark",
    items: [
      "Less waiting. With a model on your own PC, the game used to have it read the whole story again for each of the two or three things it does in a move. Now it reads what's new and remembers the rest.",
      "The storyteller sees more of the last scenes than before, about seven moves of them, and it no longer costs time.",
      "A plain attack by a rogue is a Sneak Attack whenever it can be. The extra dice never had to be asked for.",
      "\"I put the map in my pack\" puts it there.",
      "Scenes end when they're over: no more allies who stand ready and mysteries that await your next move.",
      "Stealth is only rolled when you try to be quiet, and across town isn't a journey: no more trouble on the road to the bathhouse.",
      "Selling a map or minding a shop isn't a quest, so it no longer earns a milestone.",
      "A halfling is called a halfling, and a payment written down twice is counted once."
    ]
  },
  {
    version: "1.20.0",
    title: "Every mystery has an answer",
    items: [
      "When the story opens a quest with something to find out, the game works out the truth while you read: who is behind it and why, three clues, and how it can end. The GM used to make it up as it went, so a ghost could stay a riddle for ever.",
      "The clues come one at a time, when you ask somebody who could know or look in a likely place, and a check you win always turns one up. Each one is written under its quest in the Journal, with how many are left.",
      "The first clue is easy, the second may point at the wrong person, the third doesn't. Go straight for the culprit if you think you know: whoever is under the sheet is really there.",
      "A quest like that is over when it's settled, one way or another. Then the Journal tells you what was behind it.",
      "Quests you have open now get their truth too, one after each of your next moves.",
      "The GM no longer holds a whole conversation for you: when it's your turn to say something, the scene stops."
    ]
  },
  {
    version: "1.19.1",
    title: "Straight dealing",
    items: [
      "What your own business earns comes once, at the week's end. Counting the till in the story used to pay you as well.",
      "Paid in advance is paid: whoever hired you no longer pays the same money again at the end.",
      "You can't buy a stall for 200 gp with 95 in your purse. The GM knows what you have, and so does the seller.",
      "A place you buy gets a proper name, like Bertrand's Stall.",
      "Notes, letters, songs and whispers come in their own words. No more messages that are only called cryptic.",
      "When the storyteller mostly repeats the last scene, it's asked for a new one before you see it.",
      "At midnight means at midnight: the clock follows the time you name in your move.",
      "A street, the docks and the playhouse are in town, so there's work and business there. A ruined temple is no longer a safe bed.",
      "Being friends with the manager doesn't help you with his ghost. Somebody saying no doesn't fail a quest any more, and two quests about one ghost are one.",
      "People on the ladder of the rich act like themselves when you meet them."
    ]
  },
  {
    version: "1.19.0",
    title: "In business",
    items: [
      "Own a business. Businesses, in the Journal, has sixteen for sale one after another, from a fruit stall for 100 gp to a valley with everything in it for 750,000. Each earns about a twentieth of its price every week, for good. A d20 says what kind of week it was.",
      "On a 1 there's trouble, and nothing comes in until it's settled. Send money, or go yourself: then it's a job, with a secret behind it.",
      "Buy a stall or an inn in the story (\"I pay Marlon 200 gold for his spice stall\") and it's yours in the Journal too, and pays like the others. Ask around, and people know what is for sale.",
      "Letters from the rich. Everybody you pass on the ladder of fortunes writes to you, with two or three ways to answer: a partnership, a loan with interest, a price war, a purse on a scale, an invitation from a dragon.",
      "A move can take days. \"I work at the stall for a week\" or \"I wait three days\" now does what it says: the days pass, you sleep, you're paid, and the GM tells how it went. Downtime can also just let the days go by, up to four weeks.",
      "A job ends when what was asked is done, not when it's first in sight: miners you've found still have to get out. If whoever hired you isn't there, you're paid when you tell them. Collect your pay is in the Journal, under Work.",
      "Pay the price somebody asked and it's a sale. No more checks for buying something, and no more money gone when the answer was no.",
      "Two prices in a breath, 40 for the linen and 50 for the cloves, are two offers on the table. They used to be taken as sold.",
      "What you hand over in so many words leaves your pack, \"a few coins\" are a few, and if you ask who's rich, people know.",
      "New jobs come from new people. Do something well in a shop of your own and it has a good day. A friend in the crowd no longer helps you sway the whole crowd."
    ]
  },
  {
    version: "1.18.0",
    title: "A tidier Journal",
    items: [
      "Click a heading in the Journal to fold that panel away; it stays folded until you open it. The dice log, the timeline and what the GM remembers start out folded, and the buttons at the top open what they jump to.",
      "Checks that have a number in the 2024 rules use it: swaying somebody is DC 15, hiding is DC 15, keeping the dying alive is DC 10, a lock or a rope 15, manacles 20.",
      "A check is for what you do. Looking for a loose stone is Investigation, even after a noisy climb.",
      "Search with care, with nothing against you, and you find something: what was said to be there, or the traces of whoever took it.",
      "A reward the story tells of twice is paid once, and lines from the last scene are no longer told again.",
      "One town has one set of prices, whatever the story calls its stalls and squares."
    ]
  },
  {
    version: "1.17.0",
    title: "Fortunes",
    items: [
      "Fortune, in the Journal: a ladder of the land's rich, from Dobbin Marsh the rag-and-bone man to King Osmund the Gilded, the richest in history, with you on it. Coin, trade goods, your bastion's stores and money at work all count.",
      "Pass somebody on the ladder and word gets round. The GM hears it too, and knows how each of them takes to somebody coming up.",
      "Put your gold to work: every week in town three people have a plan and no money, one safe, one a fair risk and one a wild gamble. Twelve in all. Some weeks later a letter comes, and a d20 has decided what's in it.",
      "When it goes as badly as it can, finding out what became of your money is a job, with a secret behind it and your stake to win back.",
      "How much you may put in grows with your level. Two ventures at a time.",
      "A quest ends only in a scene that has to do with it: selling wine no longer finishes the business with the herbs. A stall is part of its market, so trade goods are there too.",
      "The GM no longer sends you off to places you didn't mention."
    ]
  },
  {
    version: "1.16.0",
    title: "Quick blades",
    items: [
      "A round of a fight takes a few seconds instead of about twenty. The game keeps the books of a fight itself, so the storyteller only tells the blows, in a sentence or two. The scene after the fight is as full as before.",
      "Those sentences keep to the dice: no arrow in the shoulder on a miss, no foe slipping away while it's standing in front of you. Taking aim, hiding and other bonus actions answer at once.",
      "Every other move is quicker as well: the game's own notes after a scene, and the check before it, take about half the time to write.",
      "The storyteller knows which weapon you hold: no more arrows from a rapier. When it hurts somebody the dice didn't, that sentence is left out; it used to stop the round and ask you to try again.",
      "The first blow of a fight is always yours to roll. The scene used to tell how your opening shot went before the fight began.",
      "A town keeps its prices whatever the story calls the place: the Grand Bazaar and the Grand Bazaar square are one market.",
      "Looking into a job isn't a second quest, a trader stays behind when you go somewhere else, and the GM no longer decides for you to wait and see."
    ]
  },
  {
    version: "1.15.0",
    title: "On the table",
    items: [
      "When somebody in the story offers money for something in your pack (\"I'll give you 40 gold for the vial\"), the offer waits under the scene, On the table. Sell takes it: exactly that coin for exactly those goods. Saying \"Deal!\" does the same.",
      "Ask for more is a Persuasion check, once for each offer, for about a fifth on top. Offers last a few moves, and only while you're there.",
      "An offer used to be booked as a sale, or a wage you were promised came out of your own purse. Money now moves when it changes hands, and buying for more than you have takes what you have and says so.",
      "The day moves on by itself when the story forgets to: after nine moves or so, sooner if you go places. It never ends by itself; sleep when you like.",
      "Fights start when somebody strikes at you, not when a guard \"makes no move to attack\" or two other people come to blows.",
      "The GM no longer answers people for you, or walks you away from a scene you haven't finished.",
      "The Market stays open when somebody else leaves the stall. Trade goods are bought and sold at markets, bazaars and trading houses, not in a boutique, and the GM knows this week's prices.",
      "A full list of quests no longer keeps you from taking a job. When ideas run out, suggested actions come from your jobs and quests."
    ]
  },
  {
    version: "1.14.0",
    title: "The merchant's road",
    items: [
      "Markets and general stores have a Trade goods shelf: salt, iron, ginger, silk, saffron, gold bars. Prices follow the rule book, but differ from place to place and change every week. Buy where it's cheap, sell where it's dear.",
      "Goods sell for what they're worth there, not for half like used gear. Each place only has, and only wants, so much in a week; more as your level grows. Word from the road, in the Market, tells what other markets you know are paying.",
      "Buy or sell several at once: How many, beside the shelf.",
      "How people feel about you now counts on the dice, by the 2024 rules: someone friendly gives you Advantage when you try to sway them, someone hostile Disadvantage.",
      "A good turn warms people a step, once a day: mend a fence, carry a load, bring something back. Whoever you finish a job for becomes a friend.",
      "Jobs: the GM keeps to the job's own secret and tells all of it once you've earned it, talking the job over with whoever hired you takes no roll, and \"find the witness\" no longer becomes a second quest. A quest to find somebody is done when you find them.",
      "Three moves in the same place without getting anywhere, and the GM puts something real on the table: a name, a price, a way in. It also stopped telling you your own question back.",
      "The Update button shows up when you come back to the window, without a restart."
    ]
  },
  {
    version: "1.13.0",
    title: "Work for hire",
    items: [
      "Work, in the Journal: wherever people hire, four jobs are on offer, with new ones every few days. Forty-two of them, from a cellar that drains a barrel a night to a parrot that knows too much.",
      "Each says who pays, how much, and whether to expect a fight. One is always an errand without any, for a hero in no state for one. Think it's worth more? Ask once; it's a Persuasion check.",
      "The GM gets the whole job: the place, the foes, matched to your party, and a secret that only comes out if you look for it.",
      "When the job is done the game pays exactly what was promised, once. The pay grows from about 15 gp at level 1 to thousands.",
      "Set out and Report back put the way there and back into your next move. Two jobs at a time.",
      "A plain question or a walk somewhere no longer waits for the rules helper: those moves are about six seconds quicker."
    ]
  },
  {
    version: "1.12.1",
    title: "Kinder people, better ideas",
    items: [
      "People in the story are more like people: most help when it costs them little, there's work for whoever asks, and somebody who says no tells you what would change their mind.",
      "Honest and kind deeds take no dice roll any more; talking somebody into something still does.",
      "Downtime is there wherever you're in town among traders, so you can work a few days for coin after you've lost everything. Shops, boutiques, libraries and the like are safe places to sleep.",
      "People may call your hero by name. The game used to have the whole scene written again when they did, which took seconds and made it worse.",
      "Handing somebody their share no longer empties your whole purse: when nobody names a sum, a share is half.",
      "The GM no longer nods or agrees on your behalf, and suggested actions come from what the GM thought of before they come from words in the scene."
    ]
  },
  {
    version: "1.12.0",
    title: "A place of your own",
    items: [
      "Bastions, by the 2024 rules: from level 5 you can found a house, an inn, a tower, a keep or whatever you like, right where you stand. Look in the Journal.",
      "Twenty-nine special rooms, from a garden and a smithy to a demiplane and a war room. You choose two at level 5, more at 9, 13 and 17, and may change one each time you gain a level.",
      "Your people take orders at home and need days for them: they forge armor at half price, brew potions, make magic items and scrolls, look things up for you, train you, trade, or run the gaming tables.",
      "Every week without orders something may happen: visitors, refugees, raiders, bounty hunters, a treasure behind a wall. Defenders, walls and arms decide how a raid ends.",
      "Builders add a ballroom, a wine cellar or a wall all round, for the gold you'd expect. Stay for a week whenever you have the time; home is always a safe place to sleep.",
      "The GM knows your bastion and who lives there, and brings you what your library or your pub found out.",
      "Your fortune, in the Journal: every coin in your packs and what is tied up at home. Four new deeds, the last for 100,000 gold.",
      "Ordinary people are ordinary people: picking a fight with a farmer or an old miner no longer meets a hardened thug. A foe has a picture for that, too.",
      "When a check goes well you get what you were after in that scene, not just a hint of it. A lie told to somebody is a bluff with a roll, and the check always uses the skill's own ability.",
      "Fixed: the last blow of a lost fight could hurt you twice, and the story went on as if the fight weren't over."
    ]
  },
  {
    version: "1.11.1",
    title: "Good book-keeping",
    items: [
      "What you buy, sell, find and give away now lands in your pack and your purse nearly every time. The GM's helper writes down who has each thing now, instead of guessing at two lists.",
      "The wait after each scene is shorter: the helper is only asked about what the scene could have changed.",
      "Going somewhere opens the next scene there. Before, the people you had just left could keep talking.",
      "Ask a question and somebody answers it, or says why they won't. Just asking no longer takes a dice roll.",
      "Prices for a shop, an inn, a house, a tower, a keep and ships of your own. A shop isn't a hundred gold any more: save up.",
      "Inspiration is for giving something up to stay true to your hero, not for striking a bargain or getting caught."
    ]
  },
  {
    version: "1.11.0",
    title: "Twelve adventures",
    items: [
      "Twelve whole adventures now come with the game, written for it: places, people with something to hide, clues, choices, fights, treasure and several ways each can end. Until now the GM had to make everything up as it went.",
      "The Shattered Gate, Salt and Lanterns, Mire of Whispers, The Clockwork Abbey, Ashfall Road, Wolves of the Pale March, Beneath the Drowned Bell, The Gilded Bazaar, Thorns of the Green King, The Hollow Crown, The Last Bridge and Embers of the Old Empire.",
      "Already playing? Open the Journal and press Choose an adventure. Your story so far stays, and the GM brings the new one to you wherever you are.",
      "The GM knows the secrets, the right checks and who is waiting where, and keeps it to itself. The foes are always matched to your party, so you can play any of them at any level.",
      "The Journal shows how far along you are, the quest log follows the story, and every part you finish earns a milestone. If the GM misses that a part is over, Is the story stuck? turns the page.",
      "Begin at any level: a new campaign can start anywhere from 1 to 20, with the gold and magic items the rules give heroes of that level.",
      "Three new deeds for adventures you finish. Bane of the Dead and Giant-Killer now count every kind of undead and giant.",
      "On a wide screen the Party and the Journal stay open on either side of the story, and the story itself gets much more room. The window opens as large as your screen, and a new button makes it full-screen.",
      "The rest comes from playing a beginner who wants to get rich, on a real model. The game now follows where you are and what you paid: going to the harbor no longer leaves you at the market, and five gold for a sailor leaves your purse.",
      "Coins the GM didn't put a number on are counted by the game, with the rules' treasure dice for your level. Saying you found a million gold doesn't make it so: no roll for it, and the GM plays it for a laugh.",
      "The GM picks better checks (a bluff is Deception, asking around is Persuasion) and no longer asks for one when nothing is at stake.",
      "The GM stops deciding what your hero does, putting words in their mouth, or retelling the move you just made. People who speak have names and want something, and failing costs you.",
      "As in the 2024 rules, a natural 20 or 1 now decides attacks and death saves only. A check or a save goes by its total.",
      "The dice window says in plain words what you need to roll and how likely that is.",
      "Fixed: talking to a seller closed the market, a failed roll could earn Inspiration, dull suggested actions came up while better ones were left, and a long opening scene ran off its panel."
    ]
  },
  {
    version: "1.10.0",
    title: "Where you come from",
    items: [
      "Who your hero was born as now follows the 2024 rules, and three folk are new: aasimar, goliaths and orcs. That makes twelve.",
      "Elves choose a lineage (high elf, wood elf or drow), tieflings a legacy, gnomes forest or rock, dragonborn one of ten dragons, and goliaths one of six giants. Each brings spells, a resistance or a gift of its own.",
      "In a fight: a goliath's burn, chill, tumble, jaunt, thunder or stone skin, an orc's rush of adrenaline, an aasimar's healing hands and wings, and a dragonborn's breath in its own element, with wings from level 5.",
      "Lineage spells come once a day without a slot, in fights and in the story, even for a fighter or a rogue.",
      "A new card on the Party sheet says what your folk can do and what's left of it today. If your elf, tiefling, gnome or dragonborn was made before this update, choose their lineage there.",
      "Backgrounds went from the old list to eighteen, with all sixteen from the new book. Each raises your abilities (+2 and +1, or +1 to three), trains two skills and brings a feat. Two feats are new: Musician and Tavern Brawler.",
      "Changed: new heroes get their ability increases from the background, no longer from their ancestry. Heroes you already have keep their scores.",
      "Halflings can hide behind a friend, elves keep the better watch in camp, drow, dwarves and orcs see 120 feet in the dark, and nobody is slower than 30 feet any more.",
      "Rumors need somebody to tell them. Out in the wild the button waits until you're back among people, like the Market.",
      "The game reloads your hero, spells and pack about three times faster after every move. (How fast the GM writes still depends on the model.)"
    ]
  },
  {
    version: "1.9.0",
    title: "Magic in the story",
    items: [
      "About a hundred spells for outside a fight: Knock, Detect Magic, Speak with Animals, Charm Person, Fly, Disguise Self, Speak with Dead, Scrying, Teleport and more. Choose them in the Spells list on the Party sheet.",
      "A new Magic button beside Journal lists what each caster can cast now and what it costs. Some spells happen at once; the rest go into your next move.",
      "Or just say it: \"I cast Knock on the gate\", or \"I ask Brin to cast Light\". The game takes the slot, rolls any save in the open, and tells the GM exactly what the spell does.",
      "Rituals take no spell slot, only ten minutes longer. Wizards can cast any ritual in their spellbook, ready or not.",
      "Spells last as long as the rules say, and a caster holds one concentration spell at a time. The Magic window shows what's at work.",
      "Magic helps on checks by itself: Guidance adds 1d4, Enhance Ability gives advantage, Pass without Trace adds 10 to the whole party's Stealth, and a charm wins people over.",
      "Tiny Hut makes a long rest safe anywhere, Alarm wakes the camp in time, Goodberry and Create Food and Water feed the party, and Feather Fall catches anyone who falls.",
      "Aid and Heroes' Feast now raise your most HP until a long rest, Prayer of Healing counts as a short rest, and Invisibility and Fly come along when a fight breaks out.",
      "Druids always have Speak with Animals ready, warlocks can Contact Other Plane once a day from level 9, and paths bring their story spells too.",
      "Casters who never chose their spells now start with one or two of these in place of a fighting spell."
    ]
  },
  {
    version: "1.8.0",
    title: "Class by class",
    items: [
      "The Market opens only where somebody is selling: a shop, a market, an inn or a peddler on the road. In town, Look for a shop fills in your next move.",
      "Each shop has its own goods. A smithy has weapons and armor, an apothecary potions, an inn rooms and rations, and a market or general store has everything.",
      "All twelve classes now have what the 2024 rules give them from level 1 to 20, on a new card on the Party sheet with what's still to come.",
      "Barbarians: Brutal Strike, Instinctive Pounce and a Relentless Rage. Fighters: Tactical Mind, Tactical Shift, Studied Attacks and Indomitable.",
      "Rogues: Devious Strikes (daze, blind or knock out), two effects with one Sneak Attack, Slippery Mind and Stroke of Luck. Your Sneak Attack dice pay for them.",
      "Monks turn arrows and blades aside and send them back, spend Focus on Stunning Strike, and flurry three times from level 10.",
      "Paladins: a free smite each day, Abjure Foes, and Lay on Hands as a bonus action that also cures poison. Rangers: free Hunter's Marks, Tireless and Nature's Veil.",
      "Clerics and druids choose an order. Clerics can burn a foe with Divine Spark and call for Divine Intervention. Druids trade spell slots and Wild Shapes.",
      "Sorcerers get Metamagic: Quickened, Twinned, Heightened, Empowered, Seeking, Transmuted and Subtle, and turn spell slots into points and back.",
      "Warlocks choose invocations and a pact: the Blade fights with Charisma, and the Tome brings three more cantrips. Wizards master spells of their choice at 18 and 20.",
      "Bards learn from the cleric, druid and wizard lists from level 10, and turn spell slots into Inspiration."
    ]
  },
  {
    version: "1.7.0",
    title: "Paths of the spell",
    items: [
      "Bards, clerics, druids, sorcerers, warlocks and wizards now have four paths each too, by the 2024 rules, with features up to level 18.",
      "Bards: Lore, Valor, Dance and Glamour. Clerics: Life, War, Light and Trickery. Druids: Moon, Land, Sea and Stars.",
      "Sorcerers: Draconic, Wild Magic, Aberrant and Clockwork. Warlocks: Fiend, Archfey, Celestial and Great Old One. Wizards: Evoker, Abjurer, Diviner and Illusionist.",
      "Wild Shape is new. Choose your beast on the Party sheet, 18 of them from a wolf to a mammoth. You keep your own HP and get temporary HP on top, and you fight with the beast's armor and attacks. You can change back as a bonus action.",
      "Wild Magic surges for real: 25 things that can happen, from a flumph who wants to help to a turn as a potted plant.",
      "Diviners wake with d20s already rolled. The dice window offers them in place of your own roll, and in a fight one can settle a foe's next save.",
      "Sorcerers have sorcery points, which their paths spend. More uses for them come with the next update.",
      "Dragon spirits, phantoms and something with too many eyes can join the fight, each with a place on the map.",
      "Changed: paths from before keep their name and now work as the book says. A bard of Valor wears medium armor and carries a shield instead of having +2 AC, an abjurer's ward lasts from one fight to the next, a warlock of the Archfey steps through mist instead of frightening everyone.",
      "Fixed: ogres, trolls and other big foes can be shoved, grabbed and knocked down. Only the truly huge can't."
    ]
  },
  {
    version: "1.6.0",
    title: "Paths of the blade",
    items: [
      "Fighters, rogues, barbarians, monks, paladins and rangers now choose from four paths each at level 3, by the 2024 rules, with features all the way to level 20. The old ones gave a single feature.",
      "Rogues: Thief, Assassin, Arcane Trickster and Soulknife. Fighters: Champion, Battle Master, Eldritch Knight and Psi Warrior. Barbarians: Berserker, Wild Heart, World Tree and Zealot.",
      "Monks: Open Hand, Shadow, Mercy and Elements. Paladins: Devotion, Vengeance, Ancients and Glory. Rangers: Hunter, Gloom Stalker, Beast Master and Fey Wanderer.",
      "Your path has a card on the Party sheet: what it does, what you have left of it today and what's still to come. Below level 3 you can read ahead.",
      "A path's moves have a part of their own in the fight panel. Battle Masters choose their maneuvers, hunters their prey, beast masters a wolf or a hawk that fights beside them on the map.",
      "Eldritch Knights and Arcane Tricksters cast wizard spells, chosen in the Spells list.",
      "The fight panel is tidier: your own attacks first, then your path, your spells, and what anyone can do last.",
      "Heroes who already have one of the old paths keep it, and it now works as the book says. An assassin has advantage on foes that haven't acted yet instead of automatic critical hits, and a thief throws flasks and uses wands as a bonus action instead of getting the most from potions.",
      "Foes no longer always strike the same hero in the front line. They go for whoever is nearest at the time."
    ]
  },
  {
    version: "1.5.0",
    title: "The spellbook",
    items: [
      "There are now 175 spells; there used to be 47. Every one follows the 2024 rules: its own dice, the right saving throw, how many foes it takes in, and what a higher slot does.",
      "Casters choose their spells. The Party sheet has a Spells list with everything your class can learn. If you don't want to choose, the game keeps a good list ready for you.",
      "Wizards keep a spellbook, add two spells a level, and can copy scrolls into it.",
      "Spells go on working. Spirit Guardians burn the front line every turn, a Flaming Sphere rolls again as a bonus action, a foe on fire keeps burning until it saves.",
      "New ways to win: turn an ogre into a sheep, banish it, make it dance, put it to sleep, or talk it into going home.",
      "Shield goes up by itself when it turns a hit aside, and Counterspell answers a foe's spell. You can switch either off.",
      "Paladins have eleven smites, and a smite that misses keeps its slot.",
      "Scrolls can hold any of the new spells.",
      "Companions use their whole spell list, and their cantrips now do what the spell says.",
      "Changed: healing spells heal more (Cure Wounds is 2d8 plus your ability bonus), Sleep and Shield work as in the 2024 book, you can spend one slot a turn, and a warlock's Fireball belongs to the Fiend.",
      "Changed: a caster swinging a mace now uses Strength, like everyone else. Spells keep their own bonus."
    ]
  },
  {
    version: "1.4.0",
    title: "Feats",
    items: [
      "There are now 56 feats; there used to be five. Take one instead of an ability increase from level 4, and it also raises an ability by 1. Great Weapon Master, Sentinel, Sharpshooter, Shield Master, Polearm Master, Poisoner, War Caster and the rest each do what they say in a fight.",
      "Heroes start with an origin feat from their background: a soldier hits harder, a sage knows a little magic, a criminal acts sooner. Humans pick a second one, and an extra skill. If your hero is human, both are waiting on the Party sheet now.",
      "Lucky heroes have luck points to spend on a dice check for advantage.",
      "Epic boons open at level 19: turn a miss into a hit, or stand back up from a blow that should have felled you.",
      "Fighting styles grew from four to nine, among them Protection, Interception, Great Weapon Fighting and Blind Fighting. Defense now needs armor and Archery a ranged weapon, as in the book.",
      "Weapon training, saving throws and double proficiency can all come from feats, and the Party sheet counts them.",
      "The dice dialog is tidier, and says plainly why you have advantage or disadvantage.",
      "Changed: Alert adds your proficiency bonus to initiative instead of 5, by the 2024 rules.",
      "Fixed: a long rest made the game forget your hero's background.",
      "Fixed: Inspiration spent in the middle of a fight came back.",
      "Fixed: superior and supreme healing potions couldn't be drunk between fights."
    ]
  },
  {
    version: "1.3.0",
    title: "Two dice",
    items: [
      "Advantage and disadvantage in fights are now two dice, as in the book. Until now most conditions were worth plus or minus two. Being poisoned, frightened, restrained, blinded or knocked down, dodging, hiding, fighting in packs and fighting in the dark all roll twice and keep the better or the worse. One of each cancels out.",
      "Under each attack you can see what tilts it against the foe you've picked, and why.",
      "Someone on the ground is easy to hit up close and hard to hit from afar.",
      "A hit from up close on someone paralyzed or asleep is a critical hit. That goes for you too.",
      "If you're paralyzed you lose your turns until a saving throw shakes it off. Ghouls are now as nasty as the book means them to be.",
      "Sleep keeps a foe asleep until it's hurt or a friend spends its turn shaking it awake. Before, everyone woke up after one turn.",
      "Confusion uses the book's table: the confused wander, freeze or strike their own friends. Webs hold until a foe tears free. Faerie Fire lights up every foe who fails a save.",
      "Bless adds a d4 to attacks and saving throws. Bardic Inspiration adds a die that grows with the bard's level, spent only when a roll falls short.",
      "Sneak Attack follows the rule exactly: you need advantage or an ally beside the foe, and no disadvantage.",
      "Fixed: a natural 20 rolled with disadvantage didn't count as a critical hit."
    ]
  },
  {
    version: "1.2.0",
    title: "The Treasury",
    items: [
      "The game used to know about 15 magic items. It now knows more than 130, plus enchantments that can sit on any weapon or armor: flame tongues, frost brands, dragon and giant slayers, vorpal blades, mithral, adamantine, armor of fire resistance and so on. Each one does what it says in the fight and in your checks.",
      "Attunement works as in the book. Some items need an hour's quiet with you before they do anything, and you can be attuned to three at most. A rest fills your free places by itself, and the new Magic items list on the Party sheet lets you choose. Items you were already using stay in use.",
      "Potions: giant strength, heroism, speed, invisibility, resistance to each kind of damage, and healing potions up to supreme. Drink them in a fight as a bonus action, or from the Party sheet beforehand. They last until your next rest or until the time of day changes.",
      "Wands and staffs cast from their own charges, with their own save DC: fireballs, lightning, webs, cures, cones of cold. They get some charges back each long rest, and using the very last one risks the wand.",
      "New things to throw: acid, alchemist's fire (it keeps burning) and holy water (for fiends and the undead). The market sells all three, and antitoxin.",
      "Hoards suit your level and your hands. A low-level rogue finds uncommon things she can use; vorpal swords wait for the high levels. When you search a chest or a crypt, the GM knows a few finds that would fit you.",
      "The market has a small Magic shelf that changes every week and from town to town, and it now buys magic items at half their worth.",
      "Six days with a magic manual or tome raises an ability by 2 for good.",
      "Everyday wonders (a bag of holding, an immovable rod, boots of levitation) work in the story: the GM is told what you carry and what it does.",
      "Hover any item to see what it does. Its color shows how rare it is.",
      "Fixed: a critical hit doubled your damage bonus as well as your dice. Now only the dice are doubled, as in the book. Foes already did it right.",
      "Fixed: the help said hiding takes a roll of 13. It's 15."
    ]
  },
  {
    version: "1.1.0",
    title: "The battle map",
    items: [
      "Fights now happen on a drawn battlefield. There are sixteen kinds of place, picked from where you are in the story: forests, roads, caves, crypts, taverns, ships, castles, swamps, snowfields, deserts, lava and more. It gets dark at night, and rain, snow and fog fall on you too.",
      "Everyone in the fight has a token. All 116 monsters have their own picture, and big monsters get big tokens. Heroes show their class, or the portrait you gave them.",
      "The ring around a token shows how hurt it is: exactly for your party, roughly for foes. Hits shake the token and the damage floats up. Someone knocked prone lies on their side, someone hidden fades, and the fallen turn gray.",
      "Click a token to target it. The line under the map gives the details. If you prefer the old boxes, choose \"Show as a list\", and the game remembers.",
      "Fixed: \"I attack the wolves\" now brings more than one wolf, and a winter wolf is no longer called \"Wolf\" because you once met an ordinary one.",
      "Fixed: if a foe knocks you down before your first turn, you now stand up as your turn begins, as in the book."
    ]
  },
  {
    version: "1.0.0",
    title: "The Bestiary",
    items: [
      "65 new monsters, for 116 in all, and every level from 1 to 20 now has something to fear. Low levels get stirges, imps, spies, cockatrices, crocodiles and rust monsters. The middle gets mummies, ghosts, knights, hags, winter wolves, golems, elementals, hydras and medusas. The top gets vampire lords, storm giants, purple worms, balors, pit fiends and a lich.",
      "Each has its own trick. A stirge hangs on and drinks. A rust monster eats metal armor. A hydra regrows unless you burn it. A medusa's eyes turn you to stone. A mummy's glare terrifies.",
      "Damage types matter now. Fire does nothing to a fire elemental and double to a mummy, and a mace shatters skeletons for double damage. The fight log says when a foe is immune, resistant or vulnerable, and studying a foe tells you what hurts it.",
      "Venom is real: a giant spider's bite now burns for 2d8 more, half on a Constitution save. Before, it only gave you a penalty. Dwarves shrug off half of it.",
      "Wolves, dire wolves and big cats drag you to the ground unless you make a Strength save.",
      "A dragon is a dragon. A foe too strong for you used to be swapped, without a word, for a bandit's stats, so a \"dragon\" could have 11 hit points. Now if you pick a fight with something, you get exactly that, with a warning when it's far beyond you. If the Game Master springs a foe that's too strong, you meet a lesser one of its kind and the story says so.",
      "Fixed: the foe you name is now always the foe you fight. \"I attack the goblin\" could start a fight with a bandit called Goblin, and a dire wolf became an ordinary wolf. And \"I attack the stone giant\" no longer counts as kicking a stone.",
      "Foes who beat your initiative now take their whole turn, as in the book. They used to get one plain attack.",
      "I checked all the older monsters against the book. Dragons hit and breathe much harder, veterans and thugs get their extra attacks, and mages throw a full fireball. Ogres and young dragons lost a Legendary Resistance they never should have had.",
      "A solo tip: study a foe before you commit, and know when to run."
    ]
  },
  {
    version: "0.99.4",
    title: "Ambush!",
    items: [
      "When the encounter roll finds trouble on the road and a fight breaks out, the foes may be lying in wait. Their Stealth roll goes against each hero's passive Perception (10 + Perception). Anyone who doesn't notice them is surprised and rolls initiative with disadvantage. The story says who was caught out, or that the party spotted them in time.",
      "Fixed, from 0.99.3: after sneaking up, companions stayed hidden for the whole fight, so foes never went for them. Now they get advantage on their first attack like you do, and acting gives them away.",
      "Attacking someone who is hidden now has disadvantage, as in the book. That helps Mira when she hides alone and a foe swings at her anyway.",
      "Heroes with the Alert feat can't be caught by an ambush.",
      "Fixed: if the Game Master wrote \"evening\" just after \"night\", the game counted a whole day as gone. With the new sleep rules that could have cost you a saving throw you didn't deserve."
    ]
  },
  {
    version: "0.99.3",
    title: "Surprise and hiding, 2024 rules",
    items: [
      "Sneaking up on foes now works as in the 2024 Player's Handbook. Surprised foes roll initiative with disadvantage instead of losing their first turn, and everyone who sneaked up starts the fight unseen, with advantage on their first attack. For a rogue like Mira, that means a Sneak Attack opening right away.",
      "Surprised foes can now take a parting swing if you walk away, as in the 2024 rules.",
      "Hiding in a fight is now a DC 15 Stealth check, the 2024 number (it was 13)."
    ]
  },
  {
    version: "0.99.2",
    title: "Resourceful humans, and how fast is your GM?",
    items: [
      "Humans now get their 2024 trait, Resourceful: a human hero wakes from every long rest with Heroic Inspiration. Mira will start each day able to roll one check with advantage.",
      "The status panel (click the badge at the top) now shows how fast the Game Master writes, for example \"Writes about 15 words a second\", and how long the model took to load. Use it to compare models: under about 8 words a second feels slow."
    ]
  },
  {
    version: "0.99.1",
    title: "Going hungry by the book",
    items: [
      "Going hungry now follows the 2024 rules. If a hero has no ration for a night in the wild, they make a DC 10 Constitution save or gain a level of exhaustion. A night without food also takes no exhaustion away. Before, a hungry hero woke with only half their hit points; now the rest restores them all.",
      "A spell you're concentrating on can't need a save above DC 30, however hard the hit, as in the book.",
      "Exhaustion now also counts against the Constitution save to keep concentrating."
    ]
  },
  {
    version: "0.99.0",
    title: "Exhaustion by the book",
    items: [
      "Exhaustion now has levels, 1 to 6, as in the 2024 Player's Handbook. Each level takes 2 off every check, saving throw and attack roll: at level 2, a +5 Stealth check becomes +1. Level 6 is death. The hero sheet shows the level, like \"Exhausted 2\".",
      "Going without sleep follows the book too. Once a day and a night have passed since your last long rest, each new day calls for a Constitution save, DC 10 and 5 harder for each day after that. Fail it and you gain a level of exhaustion. The roll and result show in the story.",
      "Each long rest takes one level away, so recovering from level 3 takes three nights' sleep.",
      "When the story leaves you exhausted, that's level 1. Repeating it doesn't stack more levels; only going without sleep does.",
      "Shoving or grabbing a foe now uses the better of its Strength or Dexterity save, so a nimble goblin is harder to grab than its strength suggests (DC 12) and a clumsy zombie is easier (DC 11).",
      "Changed: in the easy GM style, exhaustion stops at level 5 instead of killing."
    ]
  },
  {
    version: "0.98.5",
    title: "Is your graphics card doing the work?",
    items: [
      "Tavernlight now asks Ollama where the Game Master's model is running. If it's on your processor instead of your graphics card, the status badge at the top says \"Running on processor (slow)\", and the status panel explains what to do. A model on the processor answers many times slower, and newer AMD cards are the usual cause.",
      "Fixed: a halfling who typed in a real-dice 1 got an error instead of their Lucky reroll. The app now rolls the reroll for you."
    ]
  },
  {
    version: "0.98.4",
    title: "Massive damage",
    items: [
      "Real rules for a crushing blow in a fight: if a hit takes a hero to 0 HP and the damage left over is at least their hit point maximum, they die outright, with no death saves. A level-1 hero with 9 HP who is down to 4 dies to a 13-damage blow. The story already worked this way; fights now do too.",
      "Relentless Endurance doesn't save a half-orc from a blow that kills outright, as in the book."
    ]
  },
  {
    version: "0.98.3",
    title: "Monsters save like their stat blocks",
    items: [
      "Every monster now saves with the ability the effect tests, using its stat-block numbers. A zombie shrugs off a Constitution save (+3) but stumbles on a Dexterity one (−2). A mage resists Hold Person far better than an ogre, and an adult red dragon laughs off Cone of Cold (+13). Before, each monster had one rough bonus for every kind of save.",
      "This covers spells (Fireball, Hold Person, Spirit Guardians and the rest), Turn Undead, a monk's Stunning Strike, the Topple mastery, Cunning Strike, and breaking free of a grapple or Hold Person."
    ]
  },
  {
    version: "0.98.2",
    title: "Lodging by the book",
    items: [
      "A room at the inn now costs 5 sp per traveler, the Player's Handbook's modest lodging, instead of 5 sp for the whole party. Alone, Mira still pays 5 sp. The Market shows the price for your party."
    ]
  },
  {
    version: "0.98.1",
    title: "Save cantrips by the book",
    items: [
      "Sacred Flame and Vicious Mockery work as in the book: the foe makes a saving throw against your spell save DC (Dexterity for Sacred Flame, Wisdom for Vicious Mockery) and takes nothing if it makes it. Before, they used an attack roll against the foe's armor. A Vicious Mockery that lands still leaves the foe hindered.",
      "Fight buttons now show cantrip damage at your level (2d8 at level 5, and so on), and spell help says which spells a save halves."
    ]
  },
  {
    version: "0.98.0",
    title: "Foes save against spells",
    items: [
      "Real rules for damage spells: foes caught by Fireball, Burning Hands, Thunderwave, Shatter, Lightning Bolt, Cone of Cold, Spirit Guardians, Moonbeam, Call Lightning, a dragonborn's breath and the high-level spells now make a saving throw against the caster's spell save DC and take half damage if they make it. Before, they always took the full amount. Great foes can spend a Legendary Resistance to make the save.",
      "Magic Missile still always hits in full, as in the book. Companions' area spells follow the same rule."
    ]
  },
  {
    version: "0.97.1",
    title: "By the book",
    items: [
      "Heal now restores exactly 70 hit points, and Meteor Swarm rolls 40d6, as in the Player's Handbook. The dice roller used to stop at 20 dice and couldn't hand out a set amount, so both had been approximated."
    ]
  },
  {
    version: "0.97.0",
    title: "Changing weapons",
    items: [
      "Typing a move like \"I draw my dagger\" or \"I switch to my bow\" shows a note with an Open the Party sheet button. Fights use the weapon picked there, so change it there and your attacks follow. This joins the rest, Market and Forage notes: when what you type needs a game rule, the button for it appears above the box."
    ]
  },
  {
    version: "0.96.9",
    title: "Forage when you ask to",
    items: [
      "Out in the wild, typing a move like \"I forage for berries\" or \"I hunt for food\" shows a Forage button: it rolls Survival once a day and puts any food you find in your pack, so the rations count at night."
    ]
  },
  {
    version: "0.96.8",
    title: "Doors aren't foes",
    items: [
      "Striking a match, kicking a door open, punching dough or shooting at a target could start a fight with a bandit out of nowhere when the model's rules reply couldn't be used. Hitting things is no longer treated as attacking someone; hitting a person or a monster still starts the fight."
    ]
  },
  {
    version: "0.96.7",
    title: "Shop when you ask to",
    items: [
      "In town, typing a move like \"I buy a healing potion\" or \"I sell my old armor\" shows a note with an Open the Market button. The Market takes the right coin and puts the goods in your pack, which the story alone doesn't always do."
    ]
  },
  {
    version: "0.96.6",
    title: "Rest when you ask to",
    items: [
      "Typing \"I take a short rest\" or \"we make camp\" only told the story: no hit points came back. Now, as you type a move like that, a note appears above the box with Short rest and Long rest buttons that apply the real rest rules (hit points, spell slots, abilities)."
    ]
  },
  {
    version: "0.96.5",
    title: "Words for a lone hero",
    items: [
      "Playing alone, the fight lines no longer talk about a party: you \"win the fight\" and \"get away safely\", and the escape banner reads \"Escaped — you got clear of the danger.\""
    ]
  },
  {
    version: "0.96.4",
    title: "The top of the road",
    items: [
      "At level 20 a barbarian becomes a Primal Champion (Strength and Constitution +4, up to 24, with the extra hit points), and a monk gains Body and Mind (Dexterity and Wisdom +4, up to 25).",
      "Taking Resilient or a companion's automatic increase can no longer pull a score that is already above 20 back down."
    ]
  },
  {
    version: "0.96.3",
    title: "Smarter backup rules",
    items: [
      "When the model's rules reply can't be used, the game picks the check from your own words. It now knows thirteen skills instead of five (Deception, Intimidation, Acrobatics, Sleight of Hand for locks, Survival for tracks, Medicine, Insight, History and more), and it matches whole words only, so \"I believe her\" no longer counts as a lie and breakfast doesn't call for Athletics."
    ]
  },
  {
    version: "0.96.2",
    title: "Mystic Arcanum",
    items: [
      "Warlocks past level 10 learn Mystic Arcanum: Circle of Death (from level 11, necrotic blast at every foe) and Finger of Death (from level 13, a single deadly bolt). Each is cast once a long rest without using a pact slot.",
      "The GM is told to suggest talking to someone only when they're actually in the scene. When your hero is alone, the suggestions should be things they can do alone."
    ]
  },
  {
    version: "0.96.1",
    title: "More from your ancestry",
    items: [
      "New elves are trained in Perception (Keen Senses), and new half-orcs in Intimidation (Menacing).",
      "Dwarves gain one more hit point every level (Dwarven Toughness). New dwarves start with it, and every dwarf gets it from their next level-up.",
      "The Party sheet names these traits under the ancestry."
    ]
  },
  {
    version: "0.96.0",
    title: "New ideas",
    items: [
      "Suggested actions don't fit? Press New ideas beside them. The GM offers a fresh set that fits the scene as it stands, skipping anything already suggested or done. The story doesn't move.",
      "The last-roll line no longer repeats itself: a plain d20 reads \"14 vs DC 10\" instead of \"14 = 14 vs DC 10\".",
      "When there are no suggestions, the panel no longer makes up three about \"the sealed ruins\"; it says to type your own move or ask for ideas."
    ]
  },
  {
    version: "0.95.2",
    title: "Suggestions that fit the scene",
    items: [
      "When the GM's own suggestions were all repeats of things you'd already seen or done, the game topped them up from a stock list, which is how you got \"Ask someone nearby what they know.\" while alone in a passage. The extra suggestions now come from the scene itself (press on down the corridor, creep toward the light, try the door, follow the tracks). Asking around is only offered when someone is actually there.",
      "A check the GM called without naming an ability rolled with no bonus at all: your hide from the guards was a bare d20 instead of d20 + 5 for Stealth. The game now works the ability out from the skill or from what you're doing, so your bonuses count."
    ]
  },
  {
    version: "0.95.1",
    title: "Heal where it matters",
    items: [
      "A companion cleric or druid of level 11 or more casts Heal on a friend missing 50 or more hit points, instead of a Cure Wounds that barely dents the wound.",
      "Heal can also be cast between fights from the healing dialog."
    ]
  },
  {
    version: "0.95.0",
    title: "Spells for the big slots",
    items: [
      "Casters past level 10 learn spells of their own: Chain Lightning (6th level, wizards and sorcerers), Sunbeam (6th, druids), Heal (6th, clerics and druids, about 70 HP), Fire Storm (7th, clerics and druids, from level 13) and Meteor Swarm (9th, wizards and sorcerers, from level 17).",
      "Companion casters reach for the new area spells first when a crowd gathers, and Evocation wizards shape Chain Lightning and Meteor Swarm around their friends."
    ]
  },
  {
    version: "0.94.1",
    title: "Scrolls only where they work",
    items: ["A scroll or wand of Hold Person used to be offered against a troll and then refused. It's now offered only when a foe it can hold is standing, and it names the foes it works on, like the spell does."]
  },
  {
    version: "0.94.0",
    title: "Levels 11 to 20",
    items: [
      "Heroes no longer stop at level 10. Each level past 10 takes three milestones, all the way to 20.",
      "Spellcasters get 6th- to 9th-level spell slots, as in the Player's Handbook. Paladins and rangers reach 5th-level slots, and warlocks get a third and then a fourth pact slot. The bigger slots cast your spells at higher power.",
      "Fighters swing three times from level 11 and four times at 20, and companion fighters do too. Damage cantrips gain another die at 11 and 17. A monk's Martial Arts die grows to d10 and then d12. Rage adds +4 from level 16, and Brutal Critical adds two and then three extra dice.",
      "Ability increases (or feats) also come at 12, 16 and 19, with an extra one for fighters at 14.",
      "Two new threats for high-level heroes: the fire giant, and the adult red dragon with its torrent of fire, three blows a turn and three Legendary Resistances. They only appear for heroes strong enough to face them.",
      "Half-elves now get Fey Ancestry too: advantage on saves against being charmed."
    ]
  },
  {
    version: "0.93.3",
    title: "Saves the whole party helps with",
    items: [
      "The features that already helped with saves in fights now help with saves in the story too: a level 6 paladin's Aura of Protection adds their Charisma to everyone's saves, a barbarian's Danger Sense gives advantage on Dexterity saves, and the Resilient feat adds your proficiency to Constitution saves."
    ]
  },
  {
    version: "0.93.2",
    title: "Sturdier with small models",
    items: [
      "Small local models often get the GM's rules reply nearly right: a DC of 30, a number written as words, a monster name the game doesn't know, an extra field. The game used to throw such a reply away and fall back on its own simple rules. It now mends the slip (a DC is kept between 5 and 25, unknown monsters are dropped) and keeps the GM's call."
    ]
  },
  {
    version: "0.93.1",
    title: "Bows up close",
    items: [
      "When your hero holds a bow or crossbow in the front lane with a foe beside them, the fight panel now says why the shot is at disadvantage and how to get clear: Disengage to the back lane, or for rogues, Cunning Action as a bonus action and shoot the same turn.",
      "The downloaded hero sheet lists the saving throws your class is trained in, with their bonuses."
    ]
  },
  {
    version: "0.93.0",
    title: "Saving throws",
    items: [
      "When something is done to your hero (a falling rock, a poisoned dart, a spell, a dragon's roar) the GM can now ask for a saving throw instead of an ordinary check. Your class's trained saves add your proficiency bonus: a rogue is trained in Dexterity and Intelligence saves, a fighter in Strength and Constitution, and so on. Until now those trained saves were on the sheet but never used.",
      "Ancestries now help with saves: gnomes roll Intelligence, Wisdom and Charisma saves with advantage (Gnome Cunning), dwarves get advantage against poison, elves against being charmed (Fey Ancestry) and halflings against fear (Brave). The dice prompt says which trait is helping.",
      "Being poisoned or frightened gives disadvantage on checks but no longer on saves, as in the rules. Exhaustion still hurts both.",
      "The recent-rolls list in the Journal can be scrolled with the keyboard."
    ]
  },
  {
    version: "0.92.4",
    title: "Tidier Market",
    items: [
      "The Market's Shelf picker no longer pokes out past the right edge of the window.",
      "The lists of goods can be scrolled with the keyboard even when the shops are shut."
    ]
  },
  {
    version: "0.92.3",
    title: "Know before you buy",
    items: [
      "The Market marks armor, shields and weapons the shopper isn't trained for (\"Not trained\"), and asks a second time before buying one. Armor you aren't trained for adds nothing to your AC: a monk once paid 5 gp for padded armor that did nothing.",
      "Cheap goods fetch at least a copper apiece: selling a torch no longer pays \"0 cp\".",
      "When a companion's Sacred Flame or Vicious Mockery fails, the foe dodges or shrugs it off, rather than being \"missed\" (those spells are saves, not attacks)."
    ]
  },
  {
    version: "0.92.2",
    title: "Every campaign, and a way to find it",
    items: [
      "The campaign list stopped at the 100 most recent campaigns, so older ones (heirs included) quietly dropped out of it. Now every campaign is listed.",
      "Once you have nine or more campaigns, a Find a campaign box sits above the list: type part of a title or a place to narrow it down."
    ]
  },
  {
    version: "0.92.1",
    title: "Poisoned blades",
    items: [
      "The Market now sells a poisoner's kit (50 gp, under Supplies). A rogue of level 5 or more who carries one gets a third Cunning Strike: Poison. It gives up 1d6 of Sneak Attack, and the foe must make a Constitution save or be poisoned: -2 on its attacks for the rest of the fight."
    ]
  },
  {
    version: "0.92.0",
    title: "Cunning Strike for rogues",
    items: [
      "Rogues from level 5 get two new fight buttons beside Sneak Attack. Cunning Strike: Trip gives up 1d6 of the sneak damage, and the foe must make a Dexterity save or fall prone (huge foes can't be tripped). Cunning Strike: Withdraw gives up 1d6 too, and after the hit you slip back to the back lane without a parting swing.",
      "Both need the same opening as a Sneak Attack: advantage, or another hero in the front line beside the foe."
    ]
  },
  {
    version: "0.91.1",
    title: "Tips beside the buttons",
    items: ["The first-fight tips now sit inside the fight panel, right above the action buttons they talk about."]
  },
  {
    version: "0.91.0",
    title: "First-fight tips",
    items: [
      "Your first couple of fights show four plain tips above the fight panel: how to pick an action and a target, what a bonus action is, why archers and casters like the back lane, and that number keys press the buttons. \"Got it\" puts them away for good.",
      "Vampire spawn and ettins now count as the threats they are when the game decides whether a fight is too much for your party: a vampire spawn as much as a troll. Small parties meet them a little later."
    ]
  },
  {
    version: "0.90.9",
    title: "Advantage rolls read right",
    items: ["With advantage or disadvantage, the Last roll line added both dice together (\"9 + 16 + 7 = 23\"). It now shows the pair and keeps the one that counts: \"(9, 16) + 7 = 23\"."]
  },
  {
    version: "0.90.8",
    title: "Readable pickers",
    items: ["A few dropdowns (like who a companion heals in Patch up) were gray with pale text and hard to read. Every dropdown now matches the rest of the app."]
  },
  {
    version: "0.90.7",
    title: "Market on narrow windows",
    items: ["In a narrow window the Market and Call it a night buttons were hidden along with Party and Journal (which have their own bar at the bottom). They now stay at the top of the campaign."]
  },
  {
    version: "0.90.6",
    title: "Smarter cleric companions, safer selling",
    items: [
      "A cleric companion of level 2 or more heals with Divine Spark (Channel Divinity) before spending a spell slot, saving the slots for later.",
      "The Market asks twice before you sell the armor a hero is wearing or the weapon they're wielding."
    ]
  },
  {
    version: "0.90.5",
    title: "Misses are shown",
    items: [
      "When a foe or a companion swung and missed in the main part of their turn, the fight log said nothing, so it looked as if foes hit you almost every time. Every miss now gets its line (\"Bandit misses Mira.\"), and a companion's missed cantrip is named (\"Brin's Sacred Flame misses the Bandit.\").",
      "Found while measuring how often foes really hit in the playtests."
    ]
  },
  {
    version: "0.90.4",
    title: "Ask the GM knows the new rules",
    items: [
      "Ask the GM now knows how the Market, a room at the inn, and the ancestry traits work, so \"How does Lucky work?\" gets a straight answer.",
      "The README lists the newer features.",
      "Behind the scenes: a new click-through test plays the app like a person would (an opening, a check, the Party and Journal, the Market, Ask the GM, a fight, a rest) and watches for any error in the browser. It came back clean."
    ]
  },
  {
    version: "0.90.3",
    title: "Successors arrive ready",
    items: [
      "When your hero falls and someone new carries the story on, they now arrive at the level the party has earned, with full HP and any ability increase or path choice waiting on their Party card. Before, a first-level newcomer could walk into a level 7 world.",
      "Divine Spark now heals 1d8 plus the cleric's actual Wisdom bonus, and 2d8 from level 7."
    ]
  },
  {
    version: "0.90.2",
    title: "Divine Spark",
    items: [
      "Clerics from level 2 can spend Channel Divinity on Divine Spark: heal an ally 1d8 + 3 from anywhere in the fight. It shares its uses with Turn Undead, so a cleric facing no undead still gets something from their Channel Divinity."
    ]
  },
  {
    version: "0.90.1",
    title: "No pointless dice",
    items: [
      "Fight actions that can't fail (Dodge, Change Lane, Disengage, Help, Rage, Bless, Hunter's Mark, Innate Sorcery and the like) used to make you roll a d20 \"vs DC 1\", and a natural 1 could even spoil them. Now they simply happen: no roll prompt, no dice, no dice line in the story.",
      "Attacks, checks, and damage and healing dice still roll as before.",
      "Found by counting every roll the class playtests made: 30 kinds of action were asking for a roll that couldn't matter."
    ]
  },
  {
    version: "0.90.0",
    title: "Closer to the 2024 rules",
    items: [
      "Sorcerers have Innate Sorcery: a bonus action, twice a long rest, that gives their spell attacks advantage for the rest of the fight. The attack buttons show it.",
      "Paladins and rangers cast spells from level 1, with two 1st-level slots, as the 2024 Player's Handbook has it. Rangers have Hunter's Mark from level 1. Heroes you already have get their slots straight away.",
      "A barbarian gets one Rage back on a short rest, like Second Wind."
    ]
  },
  {
    version: "0.89.0",
    title: "Class features grow with you",
    items: [
      "Limited-use features had the same count at level 10 as at level 1. They now grow as in the 2024 Player's Handbook:",
      "Rage: 2, then 3 at level 3, 4 at 6 and 5 at 12. Second Wind: 2, then 3 at level 4 and 4 at 10. Channel Divinity (Turn Undead): 2 from level 2, 3 from 6. Wild Shape: 3 from level 6. A monk's Flurry of Blows runs on Focus Points, one per monk level.",
      "Bardic Inspiration is now your Charisma bonus (at least 1) instead of a flat 2.",
      "Leveling up adds the new uses straight away, like new spell slots.",
      "Second Wind, Channel Divinity and Wild Shape come back one use per short rest, as the 2024 rules have it. Action Surge and Focus Points come back in full."
    ]
  },
  {
    version: "0.88.1",
    title: "Small polish",
    items: [
      "When you make a hero, the ancestry note names what it does in play: a halfling's luck, a half-orc's Relentless Endurance, a dragonborn's breath, and a tiefling's and dwarf's resistances.",
      "Once the party has a room for the night, the Market stops offering another.",
      "The Market's shelf picker is wide enough to read."
    ]
  },
  {
    version: "0.88.0",
    title: "A room at the inn",
    items: [
      "The Market has a Services shelf: a room at the inn for the party, 5 sp. In a town whose name doesn't say it's safe (a gate, a square, a crossroads), a long rest can be broken by trouble in the night. A room makes that night's rest safe, and lets you take Downtime there.",
      "The inn takes guests at any hour, even when the shops are shut for the night.",
      "The Market's Buy and Sell switch is easier to see, and the hero picker is wide enough to read their name."
    ]
  },
  {
    version: "0.87.1",
    title: "Market beside Journal",
    items: ["The Market button now sits at the top beside Party and Journal whenever there's a market to visit, as well as in the Journal's World panel."]
  },
  {
    version: "0.87.0",
    title: "The Market",
    items: [
      "A new Market button in the World panel, whenever you're somewhere that isn't the wild. Buy healing potions, rations, rope, arrows, weapons and armor at Player's Handbook prices, for whichever hero you choose. The coins come out of their purse, with change.",
      "Sell gear back for half price. Gems, magic items and odd finds are still sold through the story, to whoever the GM puts in front of you.",
      "Shops are shut at night, and there's no market out in the wild or in the middle of a fight.",
      "Every purchase and sale is written into the story so the Game Master knows, and buying armor updates your AC straight away."
    ]
  },
  {
    version: "0.86.5",
    title: "Ancestry outside fights",
    items: [
      "Hurts the story deals out now respect ancestry too. A tiefling burned by a brazier, or a dwarf pricked by a poisoned needle, takes half, and the note says why.",
      "A half-orc whose fall or trap would drop them to 0 HP stays up on 1 instead (Relentless Endurance), if they haven't used it since their last long rest."
    ]
  },
  {
    version: "0.86.4",
    title: "The GM knows your ancestry",
    items: [
      "The Game Master is told each hero's ancestry traits (a halfling's luck, a dwarf's resistance to poison, a dragonborn's breath), so the story can take them into account.",
      "While you choose who carries the story on, the header says who has fallen instead of \"No protagonist\"."
    ]
  },
  {
    version: "0.86.3",
    title: "Clearer when a hero falls",
    items: [
      "When the whole party falls, the panel now names your hero, not whichever companion was written down last.",
      "The \"who carries it on\" buttons looked grayed out. They now look like buttons you can press, and their text is easier to read.",
      "Fallen heroes on the Party sheet are easier to read.",
      "The story panel can be scrolled with the keyboard: Tab to it and use the arrow keys."
    ]
  },
  {
    version: "0.86.2",
    title: "Damage rolls read as totals",
    items: [
      "Damage and healing dice (Magic Missile, Burning Hands, Second Wind, a Breath Weapon) used to show as \"vs DC 1: success\" and a big \"Success\" on the roll card. Now they read as what they are: \"Rolled 11\", with the dice that made it."
    ]
  },
  {
    version: "0.86.1",
    title: "Dragonborn breathe",
    items: [
      "A dragonborn hero has a Breath Weapon in fights: roll 1d10 (2d10 from level 5, 3d10 from 11) and every foe takes it. It's usable as many times as your proficiency bonus (2 at first), and a long rest brings it back. The button shows how many uses are left."
    ]
  },
  {
    version: "0.86.0",
    title: "Ancestries matter",
    items: [
      "Halflings are Lucky: a natural 1 on your d20, in a check or an attack, is rolled again and the new roll stands. The roll result in the story says so.",
      "Half-orcs have Relentless Endurance: the first time a blow drops one to 0 HP they stay up with 1 instead, once until a long rest. Companions too.",
      "Tieflings take half damage from fire (dragon fire, hell hounds, a mage's fireball) and dwarves from poison (a green dragon's breath).",
      "Ancestry traits show on the Party sheet and in the downloaded character sheet.",
      "Grapple now names only the foes that aren't already held, like Hold Person and Shove."
    ]
  },
  {
    version: "0.85.4",
    title: "Zombies, not zombys",
    items: [
      "\"We fight the zombies\" named the foes Zomby 1 and Zomby 2. Monster names now come out right (Zombie, Harpy, Wolf) for every creature in the bestiary.",
      "A hero killed by a single foe is \"Killed by a young dragon\", not \"by young dragons\", and the fight log says the dragon finishes off the fallen. Captors are still named as a band (\"captive of the goblins\"), since that's who you'll have to escape."
    ]
  },
  {
    version: "0.85.3",
    title: "New heroes start with their true AC",
    items: [
      "A new hero's AC was a fixed number per class, so it ignored their ancestry's Dexterity and, for fighters, the chain mail and shield in their kit (16 instead of 18). It's now worked out from the kit and scores, the same way it is in play. Every class and ancestry pair was checked."
    ]
  },
  {
    version: "0.85.2",
    title: "Spells that can't land aren't offered",
    items: [
      "Hold Person only works on people. Against a troll, an owlbear or the undead it's no longer offered, and in a mixed fight its button says it won't work on the foe you've picked until you pick a person. Shove does the same for foes too big to push.",
      "Found by playing bards and wizards against ogres, trolls, owlbears, zombies and young dragons."
    ]
  },
  {
    version: "0.85.1",
    title: "Fight the monster you name",
    items: [
      "\"I attack the troll\" could start a fight against someone else in the scene (a gate keeper you'd just met, say) with a bandit's stats. Now the foe is the troll, with a troll's stats, whenever your action names a monster.",
      "\"I fight the owlbear\" and \"We fight the wolves\" now start a fight. Before, only words like attack or strike did. Fighting the urge to run, fighting back tears or fighting for a cause still doesn't."
    ]
  },
  {
    version: "0.85.0",
    title: "Every class, every level",
    items: [
      "All twelve classes were played from level 1 to 10 (and in fights at levels 1, 3, 5, 7 and 10, solo and with a party covering every class). What turned up is fixed here, and the whole-career run now checks itself on every release.",
      "Caster companions spend one spell slot a fight on their best single-target spell (Scorching Ray, Guiding Bolt, Moonbeam and the like) when a big foe stands against you. Hold their magic still keeps them from it.",
      "Monks move faster as they grow (Unarmored Movement, up to +20 ft at level 10) and barbarians from level 5 (Fast Movement); the sheet shows it.",
      "An empty-handed monk's sheet names their weapon: unarmed strike (Martial Arts).",
      "A blow that Cutting Words or an Arcane Ward takes to nothing now reads 'hits, but the blow does no harm' instead of 'for 0 damage'.",
      "Fighters reaching level 3 were told they gained Improved Critical whatever path they took. Only Champions get it, and now only they are told.",
      "Spell damage now counts toward each hero's total in the end-of-fight summary.",
      "A companion from an older save that never recorded its main ability no longer stops a level-up."
    ]
  },
  {
    version: "0.84.3",
    title: "Class kits by default",
    items: ["A hero made without any starting items always gets their class kit (a barbarian's greataxe, a fighter's sword and shield), never a stray torch and dagger."]
  },
  {
    version: "0.84.2",
    title: "Fixes from a class-by-class playtest",
    items: [
      "Fixed: knocking out the last foe with a bonus action (a monk's Flurry of Blows, a Spiritual Weapon, an off-hand swing...) left the fight open with no one to hit. The fight now ends right there, and any fight already stuck like that closes when you open it.",
      "Grapple is no longer offered when every foe is already held."
    ]
  },
  {
    version: "0.84.1",
    title: "Mira's armor",
    items: [
      "Fixed: the sample hero, Mira Voss, was made without the leather armor her AC 14 assumed, so the new armor rule dropped her to 13. Mira now gets that leather armor back (once), and her AC is 14 again.",
      "When a hero's AC changes because of armor bought, found, given or dropped, the story log says so (\"Mira Voss: Studded leather armor, AC 14 → 15\").",
      "Companions who join along the way arrive with the AC their armor gives."
    ]
  },
  {
    version: "0.84.0",
    title: "Armor everywhere",
    items: ["The GM sees each hero's up-to-date AC even on the very first scene of a new campaign, before the Party tab has been opened."]
  },
  {
    version: "0.83.9",
    title: "Silver and magic",
    items: [
      "A silvered weapon (\"silvered longsword\", \"silver dagger\") can now be picked under Fights with and hits like the ordinary weapon, while still biting werewolves.",
      "Foes that shrug off ordinary weapons now check the weapon in your hand, not a magic one left in your pack."
    ]
  },
  {
    version: "0.83.8",
    title: "Magic you actually use",
    items: [
      "Magic items now help only when they're in use: a +1 weapon only when it's the one you fight with, +1 armor only when it's the armor you wear (a wizard can't wear +1 chain mail), a magic shield only with a hand free, and bracers of defense only without armor or a shield. Cloaks and rings of protection still always help.",
      "Before, a +1 dagger tucked in the pack quietly improved a bow; that's fixed."
    ]
  },
  {
    version: "0.83.7",
    title: "Two hands, no shield",
    items: ["Fighting with a two-handed weapon (greataxe, greatsword, a bow or crossbow...) leaves no hand for a shield, so the shield's +2 AC doesn't count while that's your weapon. The party card says so; pick a one-handed weapon under Fights with to use the shield again."]
  },
  {
    version: "0.83.6",
    title: "Know your weapons",
    items: [
      "Fights with, under Inventory, marks any weapon your hero isn't trained with (\"greataxe (untrained: no proficiency bonus)\"), so you know before you pick it.",
      "Ask the GM knows what armor each hero wears."
    ]
  },
  {
    version: "0.83.5",
    title: "Armor for sale",
    items: ["Shopkeepers now know the price of every armor, from padded (5 gp) and studded leather (45 gp) to a breastplate (400 gp) and plate (1,500 gp)."]
  },
  {
    version: "0.83.4",
    title: "Weapon training",
    items: [
      "Rogues and monks now need training to fight well with a weapon, as in the 2024 rules: rogues with simple weapons and martial ones that are finesse or light (rapier, shortsword, scimitar, hand crossbow...), monks with simple and light weapons. Swing an untrained weapon, like a rogue with a greataxe, and you lose your proficiency bonus to hit. Fighters, barbarians, paladins and rangers are trained with everything."
    ]
  },
  {
    version: "0.83.3",
    title: "Quiet, everyone",
    items: [
      "When the party sneaks together, a companion in noisy armor rolls with disadvantage too, and the group check says so (\"chain mail is noisy\").",
      "The README now lists tonight's additions."
    ]
  },
  {
    version: "0.83.2",
    title: "Clanking armor",
    items: [
      "Heavy armor and some medium armor (padded, scale mail, half plate, ring mail, chain mail, splint, plate) give disadvantage on Stealth, as in the rules, when sneaking in the story or hiding in a fight. Leather, studded leather, hide, chain shirt and breastplate are quiet.",
      "The GM now knows what armor each hero wears, and your downloaded hero sheet lists it."
    ]
  },
  {
    version: "0.83.1",
    title: "What you're wearing",
    items: ["Party cards now say where the AC comes from: \"AC 18 (Chain mail and shield)\", \"AC 13 (No armor)\", or why armor you carry doesn't help (\"not trained for chain mail\")."]
  },
  {
    version: "0.83.0",
    title: "Armor matters",
    items: [
      "Your AC now comes from the armor you actually carry, as in the rules: leather 11 + Dex, studded leather 12 + Dex, chain shirt 13 + Dex (up to +2), chain mail 16, plate 18, and a shield adds 2. Your class decides what you can wear (a wizard gets nothing from chain mail). Barbarians and monks keep their Unarmored Defense.",
      "Buy, find, give away or drop armor and your AC follows. Magic armor, cloaks and rings still add their bonus on top.",
      "Heads-up for existing heroes: someone carrying no armor now has 10 + Dex. Mira, for one, carries none, so her AC is 13; leather armor costs 10 gp and brings it back to 14."
    ]
  },
  {
    version: "0.82.1",
    title: "Forage",
    items: [
      "Out in the wild, Forage (beside the rest buttons in the Journal) sends your best survivor looking for food for a few hours: a Survival check, DC 10 in forests, fields and hills, 15 in deserts, mountains, caves and ruins. Success finds 1d6 + Wisdom days of rations. Once a day."
    ]
  },
  {
    version: "0.82.0",
    title: "Rations",
    items: [
      "Food now matters in the wild. A long rest in a forest, on the road, in a cave or a ruin eats a ration per hero, from their own pack or a friend's. Anyone who goes hungry still rests but wakes with only half their hit points. In towns, inns, temples, markets and city streets, food can be bought, so nothing is counted there.",
      "The Journal tells you, under the rest buttons, when you're out in the wild and how many rations the party carries. New heroes start with three days of rations; they cost 5 sp a day in shops.",
      "In a smaller window, the icon buttons at the top show their names when you hover over them."
    ]
  },
  {
    version: "0.81.4",
    title: "Screen reader fixes, part two",
    items: ["In a smaller window, the top buttons (Heroes, Lore, Vault...) show only icons; they now still have their names for screen readers and voice control."]
  },
  {
    version: "0.81.3",
    title: "Screen reader fixes",
    items: ["The voice button, Work on it, Download sheet and the hit point bar now read out names that match what's on screen, so voice control and screen readers find them."]
  },
  {
    version: "0.81.2",
    title: "Small things",
    items: [
      "The GM's tidier memory applies to older saves straight away, not only after the next scene.",
      "Hover a glaive, halberd or sickle in your pack for what it does, and versatile weapons (spear, battleaxe, warhammer, trident) now show their two-handed damage."
    ]
  },
  {
    version: "0.81.1",
    title: "Tidier scene buttons",
    items: ["Tell it again, With a note and Take back my move now sit together at the top right of the scene."]
  },
  {
    version: "0.81.0",
    title: "Tell it differently",
    items: [
      "Tell it again can now take a note: press With a note, say what you'd like done differently (\"Mara should be friendlier\", \"less gore\", \"more about the vault\"), and the GM retells the scene with it in mind. The note counts for that one scene, and the rules, the dice and established facts still stand."
    ]
  },
  {
    version: "0.80.2",
    title: "Name ideas",
    items: [
      "Making a hero? Suggest a name, under the name box, offers one that fits the ancestry you picked (a dwarf gets a dwarvish name). Press it again for another."
    ]
  },
  {
    version: "0.80.1",
    title: "World ideas",
    items: [
      "Stuck for a world? When you start a new campaign, Try another idea fills in one of twelve starting points (a haunted fen, a desert bazaar, a fey forest's bargain, a sunken temple and more). Change any of it before you go on."
    ]
  },
  {
    version: "0.80.0",
    title: "Delete a campaign",
    items: [
      "Settings → Current adventure can now delete a campaign for good (archive only hid it). You type the campaign's name to confirm, and a backup of your whole save is made first, so you can still get it back from Backups. Your Obsidian vault notes are left alone."
    ]
  },
  {
    version: "0.79.1",
    title: "Prisoners",
    items: [
      "Foes who surrender (to your demand, or when their nerve breaks) become a fact the GM keeps: your captives are still there to question, free or hand over, rather than forgotten in the next scene."
    ]
  },
  {
    version: "0.79.0",
    title: "Yield!",
    items: [
      "New in fights against people: once one of them falls, Demand Surrender. It's an Intimidation check: DC 15, 3 easier once half their side is down, 2 harder for each extra foe still standing. Succeed and the rest throw down their weapons (the fight is won and they're your captives); fail and they fight on. Once a fight. Beasts, undead and the fearless can't be talked down.",
      "Each quest in the Journal has Work on it, which puts \"I work on the quest: ...\" into your next move."
    ]
  },
  {
    version: "0.78.1",
    title: "Seek them out",
    items: [
      "Each person on your People list has a Talk button: \"I seek out Mara to talk.\" becomes your next move, ready to send or change."
    ]
  },
  {
    version: "0.78.0",
    title: "Head back",
    items: [
      "Under the Map in your Journal, Head to lists the places you've been: pick one and \"I head to ...\" becomes your next move, ready to send or change. The road there still has its usual chance of trouble."
    ]
  },
  {
    version: "0.77.3",
    title: "A quicker referee",
    items: [
      "The rules referee (which decides whether your move needs a roll) reads a shorter monster list each turn, so a local model answers a little faster. Nothing about how monsters fight has changed."
    ]
  },
  {
    version: "0.77.2",
    title: "A tidier GM memory",
    items: [
      "What the GM remembers no longer fills up with the same fact said twice (\"the patrol is erratic\", \"the patrol remains erratic\"): only the newest wording is kept, leaving room for facts that matter.",
      "The GM's notes on your party are shorter, so a local model reads them faster."
    ]
  },
  {
    version: "0.77.1",
    title: "Travel light",
    items: [
      "Clear out junk: under Inventory on the Party tab, Give or leave behind now lets you leave things behind for good (it asks once more first). It works traveling alone too."
    ]
  },
  {
    version: "0.77.0",
    title: "The weapon decides",
    items: [
      "Your weapon now decides whether you use Strength or Dexterity, to hit and for damage, as in the rules: bows use Dexterity, finesse weapons (dagger, rapier, shortsword, scimitar, whip) the better of the two, and other melee weapons Strength. A fighter with a longbow aims with Dexterity; a rogue who picks up a greataxe swings it with Strength. Monks still use the better of the two with their weapons and fists.",
      "Fights already under way catch up when you change weapons."
    ]
  },
  {
    version: "0.76.1",
    title: "Two hands",
    items: [
      "Versatile weapons hit harder in two hands, as in the rules: a longsword, battleaxe, warhammer or trident does 1d10 and a quarterstaff or spear 1d8 when you don't carry a shield. With a shield in your pack, you fight one-handed."
    ]
  },
  {
    version: "0.76.0",
    title: "Rumours",
    items: [
      "Need a lead? Listen for rumors in the Journal: the GM offers three things you could chase around where you are (a paying job, a danger or mystery, something tied to your story), now and then one hinting at your hero's own goal. Follow this puts it in your next move, ready to change. Rumors can be wrong, and the GM keeps them in mind.",
      "The Party sheet calls your character \"your hero\" and its sections are easier to click."
    ]
  },
  {
    version: "0.75.1",
    title: "A plainer Journal",
    items: [
      "Progress reads \"1 milestone to level 2 (0 earned)\" instead of \"Milestones: 0 · level 2 at 1\".",
      "The Timeline names who spoke in plain words (You, Game Master, Dice, Rules), and Story so far no longer lists the same entry twice in a row."
    ]
  },
  {
    version: "0.75.0",
    title: "Take back my move",
    items: [
      "Didn't mean that? Take back my move (beside Tell it again) undoes your last move and puts your words back in the box so you can change them. Like Tell it again, it works when nothing but the telling changed: scenes with dice rolls, fights, or items, health or quests changing stand as they are."
    ]
  },
  {
    version: "0.74.1",
    title: "Nights in the vault",
    items: [
      "Call it a night adds up the coins you found (25 sp, not 13 sp, 12 sp) and writes Tonight at the table at the top of that day's session note in your Obsidian vault."
    ]
  },
  {
    version: "0.74.0",
    title: "Call it a night",
    items: [
      "New Call it a night button beside Journal: see what happened tonight (moves, fights, loot, quests, deeds and levels), save a backup, and have the GM open with a recap next time, with no two-hour wait.",
      "The GM's narration fixes more verbs when it turns your name into you (\"you throw down your blade and surrender\", not \"you throws ... surrenders\"). Dialogue is left as the characters said it."
    ]
  },
  {
    version: "0.73.1",
    title: "A tidier scene",
    items: [
      "Previously on... now sits at the top of the scene instead of pushing the story down, and it's skipped when it would only repeat the scene in front of you.",
      "The scene is headed by who's speaking in plain words (The Game Master), and fight cards no longer repeat the lane they're already standing in."
    ]
  },
  {
    version: "0.73.0",
    title: "Share the load",
    items: [
      "Give things to each other between fights: open Inventory on the Party tab, choose Give something to another hero, pick the item (coin too) and how many. The story log notes the hand-off.",
      "Fixed: a fight that began before an update could keep using old weapon damage (a shortbow hitting for 1d8). Fights in progress now use your current weapon."
    ]
  },
  {
    version: "0.72.1",
    title: "What the rules settle, the GM keeps",
    items: ["Fixed: when a fight ended in surrender or defeat, the GM's next scene could forget it had happened. Facts that the rules settle now always reach the GM's memory."]
  },
  {
    version: "0.72.0",
    title: "Surrender",
    items: ["Fighting people who could take you prisoner (guards, bandits, cultists), you can now Surrender instead of fighting to the bitter end. The fight stops, nobody gets hurt, and the party is taken captive. What happens next is up to your captors, and to you: talk, bargain, wait or escape."]
  },
  {
    version: "0.71.2",
    title: "How to play, brought up to date",
    items: ["How to play (behind the ? button) now covers tonight's additions: a new section, When the GM gets it wrong, plus companion orders, portraits, groups, grudges and quests that fail."]
  },
  {
    version: "0.71.1",
    title: "A clean slate for questions",
    items: ["Ask the GM has a Clear these link to tidy away old questions and answers."]
  },
  {
    version: "0.71.0",
    title: "Try another opening",
    items: ["Not grabbed by how a new adventure starts? Before your first move, Try another opening (above the scene) has the GM open it a different way."]
  },
  {
    version: "0.70.6",
    title: "One look for the Journal",
    items: ["Every text box and button in the Journal now has the same dark look, so the story search, notes and Ask the GM boxes no longer look like they came from another app."]
  },
  {
    version: "0.70.5",
    title: "Journal jumps, tidier",
    items: ["The Journal's quick-jump row now sits flush at the top while you scroll, with nothing peeking out above it."]
  },
  {
    version: "0.70.4",
    title: "Find your way around the Journal",
    items: ["The Journal has grown, so there's now a row of quick jumps at the top (World, Your table, Story, Foes, Map, Log) that stays in view as you scroll. Foes and Map appear once there's something in them."]
  },
  {
    version: "0.70.3",
    title: "Back up now",
    items: ["Settings → Backups has a new Back up now button: keep a copy of your save whenever you like, say before a risky choice. The last ten you make are kept, alongside the daily copies."]
  },
  {
    version: "0.70.2",
    title: "The GM answers out loud",
    items: ["With the GM's voice switched on, answers to Ask the GM are now read aloud too."]
  },
  {
    version: "0.70.1",
    title: "Magic for sale (rarely)",
    items: ["When you shop, the GM now knows what magic items cost: uncommon ones such as boots of elvenkind or a wand of magic missiles are 400 gp each, but only in big cities and rarely in stock. It also uses the exact names, so whatever you buy works in play."]
  },
  {
    version: "0.70.0",
    title: "Tell the GM what you'd like",
    items: [
      "The Journal has two new boxes. More of this, please: tell the GM what you enjoy (puzzles, haunted places, banter with companions) and it offers more of it when it fits.",
      "My hero's own goal: the GM now and then lets a hint, a rumor or a chance toward it turn up, without ever handing it over for free."
    ]
  },
  {
    version: "0.69.3",
    title: "Tidier lane picker",
    items: ["The Destination picker for changing lane now sits under its own button, instead of looking like part of the button beside it."]
  },
  {
    version: "0.69.2",
    title: "Clearer fight buttons",
    items: ["Everyday fight buttons now say what they do in plain words. For example, Grapple reads \"Athletics: hold it so it can't run\" and Study reads \"Knowledge check: learn what it can do\", instead of just repeating their names."]
  },
  {
    version: "0.69.1",
    title: "Nick and the off hand",
    items: ["Fixed: a hero whose weapon has the Nick mastery (dagger, scimitar, light hammer, sickle) already gets the off-hand swing as part of their attack, so they no longer get a second one as a bonus action."]
  },
  {
    version: "0.69.0",
    title: "Know your enemy",
    items: [
      "New Study action in fights: recall what you know of a foe with the right knowledge skill (Religion for the undead, History for people, Nature for beasts, Arcana for the rest). Success tells you its toughness, armor, how hard it hits and its tricks.",
      "What you learn goes straight into the Foes faced notes, with no need to beat two of them first, and it stays learned for that kind of foe."
    ]
  },
  {
    version: "0.68.1",
    title: "Grudges",
    items: ["Foes who got away don't just wait. Each day that passes there's a 1-in-6 chance the most recent one comes looking for you, so long downtime makes it likelier. The GM brings them into the scene, perhaps with friends."]
  },
  {
    version: "0.68.0",
    title: "The world moves on",
    items: ["After you spend a few days in downtime, the GM opens your next scene by showing something that changed while you were busy: news, a rumor, or a foe or group making its move."]
  },
  {
    version: "0.67.3",
    title: "Portraits in your vault",
    items: ["Hero portraits are copied into your Obsidian vault (a Portraits folder in each campaign) and shown at the top of each hero's note."]
  },
  {
    version: "0.67.2",
    title: "Status bar fix",
    items: ["Fixed: with a portrait, the hero's name and HP in the bar above the story were squeezed into a narrow column."]
  },
  {
    version: "0.67.1",
    title: "Your face in the corner",
    items: ["Your hero's portrait now also shows as a small picture beside their name in the bar above the story, and portraits are framed from the top so faces aren't cut off."]
  },
  {
    version: "0.67.0",
    title: "Portraits",
    items: ["Give your heroes a face: each card in the Party tab has Add a portrait. Pick a PNG, JPEG or WebP picture (up to 5 MB), for example one you made in ComfyUI, and it shows at the top of their card. Change or remove it any time."]
  },
  {
    version: "0.66.2",
    title: "Groups in your vault",
    items: ["Your Obsidian vault's campaign note now has a Groups section: how the city watch, guilds and others regard you, and why. How to Play explains Help in fights."]
  },
  {
    version: "0.66.1",
    title: "Help in a fight",
    items: ["With a companion at your side, you can now Help from the front line: distract a foe so your companion's next attack on it has advantage."]
  },
  {
    version: "0.66.0",
    title: "Orders for companions",
    items: [
      "Each companion's card in the Party tab now has Orders for fights: Go all out (as before), or Hold their magic. Holding, they fight with weapons and cantrips and keep their spell slots for later, only spending one to heal someone who has dropped to 0 HP.",
      "Orders stick until you change them, even through rests."
    ]
  },
  {
    version: "0.65.0",
    title: "Pin what matters",
    items: ["The GM keeps up to 20 facts in mind, so the oldest drop off as new ones arrive. Now you can pin up to five in the Journal's What the GM remembers list, and pinned facts never drop off."]
  },
  {
    version: "0.64.1",
    title: "Tell it again, only when it can",
    items: ["The Tell it again button now only shows for a scene that answered one of your moves, not for the opening scene."]
  },
  {
    version: "0.64.0",
    title: "Tell it again",
    items: [
      "If the GM's last scene came out wrong (garbled, the wrong voice, your hero doing things you didn't say), the new Tell it again button above the scene undoes that telling and sends your move again for a fresh one.",
      "It's a retelling, not a do-over: a scene where dice were rolled, a fight began, a quest moved, or anyone's items, health or level changed stands as it is."
    ]
  },
  {
    version: "0.63.2",
    title: "Tidier lists",
    items: ["The ✕ for taking someone off the People list now sits neatly beside their name, and the button for giving up a quest is shorter."]
  },
  {
    version: "0.63.1",
    title: "Tidy the People list",
    items: ["If the GM puts someone on your People list by mistake, the ✕ next to their name takes them off it, and out of the GM's memory."]
  },
  {
    version: "0.63.0",
    title: "Quests can fail",
    items: [
      "Quests can now fail in the story: if someone you were meant to save dies or a deadline passes, the GM marks the quest failed.",
      "You can give up a quest yourself from the Journal (it asks you to confirm). Failed and abandoned quests earn nothing, and they make room for new ones, since you can have at most five active."
    ]
  },
  {
    version: "0.62.0",
    title: "What the GM remembers",
    items: [
      "The Journal now shows the facts the GM keeps in mind every turn. Local models sometimes record something wrong: click the ✕ next to a fact to strike it out.",
      "You can also add a reminder (\"The iron door needs a brass key\") and the GM will treat it as established from your next move on."
    ]
  },
  {
    version: "0.61.1",
    title: "More level features",
    items: [
      "Monks get Empowered Strikes at level 6: their blows count as magical, so stony and ghostly hides no longer shrug them off.",
      "Paladins get Aura of Courage at level 10: while they're on their feet, the party can't be frightened."
    ]
  },
  {
    version: "0.61.0",
    title: "Seasoned heroes",
    items: [
      "Rogues get Reliable Talent at level 7: on a check with a skill you're trained in, a d20 below 10 counts as a 10. The roll says when it kicked in.",
      "Barbarians get Feral Instinct at level 7: initiative is rolled twice and you keep the better."
    ]
  },
  {
    version: "0.60.1",
    title: "Monk footwork",
    items: ["Monks from level 2 get Patient Defense (Dodge as a bonus action) and Step of the Wind (change lane as a bonus action, with no parting swing)."]
  },
  {
    version: "0.60.0",
    title: "Steady Aim",
    items: ["Rogues learn Steady Aim at level 3: a bonus action that gives your next weapon attack advantage this turn, so a Sneak Attack is ready even when you fight alone."]
  },
  {
    version: "0.59.1",
    title: "Hands-on needs reach",
    items: ["Shove and Grapple now only show up when you're in the front line, since you have to be close enough to lay hands on the foe."]
  },
  {
    version: "0.59.0",
    title: "Anyone can Hide",
    items: [
      "From the back lane, anyone can now spend their action to Hide: a Stealth check (DC 13). Hidden, you're harder to pick out, and your next attack comes from hiding. For a rogue that's a Sneak Attack opening even at level 1.",
      "Hiding now uses your real Stealth bonus (expertise included), for a rogue's Cunning Action too, and boots or a cloak of elvenkind give advantage on it."
    ]
  },
  {
    version: "0.58.0",
    title: "Wondrous items",
    items: [
      "New magic items that work while they're in your pack: boots or a cloak of elvenkind (advantage on Stealth), eyes of the eagle (Perception), eyes of minute seeing (Investigation), gloves of swimming and climbing (Athletics), gloves of thievery (+5 Sleight of Hand, lockpicking included) and goggles of night (see in the dark).",
      "Wand of magic missiles: anyone can fire Magic Missile from it in a fight without a spell slot. It has 7 charges, and a long rest recharges it.",
      "Great foes' hoards can now hold any of these, and the GM can hand them out by name."
    ]
  },
  {
    version: "0.57.0",
    title: "Ask the GM",
    items: [
      "New Ask the GM box at the top of the Journal: ask a question out of character, the way you would across a real table. \"Would Mira know who runs this town?\", \"How does grappling work?\". The GM answers from what's been established and the rules, and won't give away secrets.",
      "Asking never moves the story, the clock or the dice, and isn't written into your adventure. Your last few questions and answers stay in the box."
    ]
  },
  {
    version: "0.56.0",
    title: "Two blades",
    items: [
      "With a light weapon in each hand (a shortsword and a dagger, two daggers, a pair of handaxes) you get an Off-hand Attack in fights: a bonus action, so you still get your action. Its damage gets no ability bonus.",
      "New fighting style, Two-Weapon Fighting: your off-hand attacks add your ability bonus to their damage."
    ]
  },
  {
    version: "0.55.0",
    title: "Downtime",
    items: [
      "In an inn, temple, town or other safe place, the Journal now has a Downtime button. Spend 1 to 7 days working a trade for coin, brewing healing potions (25 gp of herbs each), carousing (a good night can earn Inspiration and new friends) or researching something you name, so the GM can hand you a real lead.",
      "The days pass on the clock, the party sleeps each night and ends the downtime fully rested, and the GM hears what came of it.",
      "Fixed: Inspiration no longer vanishes when you take a long rest."
    ]
  },
  {
    version: "0.54.1",
    title: "Disengage",
    items: ["Anyone in the front line can now Disengage: spend your action to back out to the rear without the foes there getting a parting swing at you."]
  },
  {
    version: "0.54.0",
    title: "Groups remember you",
    items: [
      "The GM now keeps track of how groups feel about you, not just single people: the city watch, a thieves' guild, a village, a cult. Every member shares the group's feeling, so trouble with one guard follows you to the next.",
      "The Journal has a new Groups list showing each group, how it regards you and why."
    ]
  },
  {
    version: "0.53.0",
    title: "Grapple",
    items: [
      "Everyone can now Grapple in a fight: an Athletics check to grab a foe. While you hold it, it has to fight you and can't run away. If its side breaks, it is taken captive instead of escaping, so you can question it.",
      "The foe pulls against your grip at the start of each of its turns, and gets loose if you fall or step back to the rear. Huge foes can't be held."
    ]
  },
  {
    version: "0.52.0",
    title: "One long rest a day",
    items: ["As in the rules, you can't take another long rest straight after waking from one. Once the day wears on into evening you can sleep again. Short rests are fine any time."]
  },
  {
    version: "0.51.1",
    title: "Road talk",
    items: ["When you set off on a journey with companions, one of them may now chat along the way: a joke, a worry, a memory or a remark about the land, true to who they are. Not when trouble is coming, though."]
  },
  {
    version: "0.51.0",
    title: "The dead stay dead",
    items: [
      "Named foes you kill or capture (Captain Rusk, not \"Bandit 2\") are now remembered. The GM knows they're dead and stay dead, or in your hands, and that others may mourn or avenge them. The People list in your Journal marks them \"Slain by the party\".",
      "The GM also has clearer examples for setting check difficulty, so not every check is DC 15."
    ]
  },
  {
    version: "0.50.2",
    title: "Know your odds",
    items: ["Attack buttons now say beforehand if the roll will have advantage (hiding, Vex, Reckless) or disadvantage (shooting with a foe in your face), or that the two cancel out."]
  },
  {
    version: "0.50.1",
    title: "Companions drink their potions",
    items: ["A companion down to a quarter of their HP now drinks a healing potion from their own pack (the greater kind first) as a bonus action, and still fights that turn."]
  },
  {
    version: "0.50.0",
    title: "Foes at large",
    items: [
      "Enemies who flee a fight, or whom you flee from, are now remembered. The GM knows who's still out there and may bring them back for revenge, have them warn their friends, or let you run into them again. The Journal's Foes panel lists who's still at large, and a foe you beat later drops off the list.",
      "Your earned deeds now also appear in your Obsidian vault's campaign note."
    ]
  },
  {
    version: "0.49.1",
    title: "Thieves' tools",
    items: ["A rogue carrying thieves' tools or lockpicks now adds their proficiency when picking a lock or disarming a trap, however the GM names the check."]
  },
  {
    version: "0.49.0",
    title: "Hold Person",
    items: ["New spell for clerics, bards, wizards, sorcerers, warlocks and druids from level 3: Hold Person. A person (not a beast or monster) who fails a Wisdom save is paralyzed: it loses its turns, everyone hits it more easily, and rogues get a Sneak Attack opening. It tries to break free each turn, and the spell needs concentration. It can turn up on scrolls too."]
  },
  {
    version: "0.48.1",
    title: "Monsters crit too",
    items: ["As in the rules, a monster's (or companion's) natural 20 is now a critical hit that rolls extra damage dice, and a natural 1 always misses, however weak your armor."]
  },
  {
    version: "0.48.0",
    title: "Archers in the back line",
    items: [
      "A hero whose chosen weapon is a bow, crossbow, sling or darts now starts fights in the back line.",
      "Shooting while you stand in the front line with a foe there in your face is at disadvantage, as in the rules. Step back first (Cunning Action does it without a parting swing) or switch to a melee weapon."
    ]
  },
  {
    version: "0.47.1",
    title: "No wasted buffs",
    items: ["Rage, Mage Armor, Shield and other effects you put on yourself are no longer offered again while they're already on you, so you can't waste a use or a slot by accident."]
  },
  {
    version: "0.47.0",
    title: "Shove",
    items: ["Everyone can now Shove in a fight: an Athletics check to knock a foe prone. Until it climbs back up on its turn, everyone hits it more easily and a rogue gets a Sneak Attack opening. Giants, trolls, dragons and other huge foes are too big to shove."]
  },
  {
    version: "0.46.0",
    title: "Expertise",
    items: [
      "Rogues now have Expertise from level 1: double proficiency in two skills (Stealth and Perception if they're trained, else their other trained skills), and two more at level 6. Bards get it at levels 3 and 10. Bards also get Jack of All Trades at level 2: half proficiency on checks they're not trained in.",
      "Skills marked ★ on the Party tab have Expertise, and the bonuses shown there are exactly what the game rolls. Passive Perception counts Expertise too.",
      "Fixed: Sleight of Hand checks didn't count your training."
    ]
  },
  {
    version: "0.45.1",
    title: "Extra Attack, two real swings",
    items: ["From level 5, a fighter's, paladin's, ranger's, barbarian's or monk's Weapon Attack used to be one roll that hit for double damage or missed completely. Now it's two swings, as in the rules: your roll, then a second attack roll of its own. If the first blow drops the foe, the second goes to another one."]
  },
  {
    version: "0.45.0",
    title: "Monsters save like monsters",
    items: ["Foes used to resist spells, Topple and Stunning Strike with the same +1 bonus, whether they were a goblin or a dragon. Now each monster has its own saving throw bonus: dragons +5, mages, priests and vampire spawn +3, trolls and veterans +2, mindless zombies and skeletons +0, a sluggish gelatinous cube −2. Your spells land more on the weak and less on the mighty."]
  },
  {
    version: "0.44.2",
    title: "Shield and Rage numbers",
    items: ["The Shield spell now gives +5 AC, as in the rules (it gave +2). Rage damage grows to +3 at level 9, and it now counts on Sneak Attacks too."]
  },
  {
    version: "0.44.1",
    title: "Companions get Extra Attack",
    items: ["Fighter, paladin, ranger, barbarian and monk companions now attack twice a turn from level 5, as you do."]
  },
  {
    version: "0.44.0",
    title: "Multiattack",
    items: [
      "Big monsters now attack as often as their stat blocks say. Trolls, bandit captains, manticores and giant scorpions strike three times a turn. Veterans, owlbears, hill giants, ettins, wights, werewolves, vampire spawn, gargoyles, bears, wyverns and dragons strike twice. If the first blow drops someone, the next one goes to another target.",
      "Their damage per hit was adjusted to fit, so most are a little more dangerous than before, as the real rules make them. Check the danger rating before you charge in."
    ]
  },
  {
    version: "0.43.3",
    title: "Divine Smite done right",
    items: ["Divine Smite is now your weapon's damage plus 2d8 radiant, as in the rules, instead of a flat 3d8+2: 3d8 against undead, and 1d8 more for each slot level above 1st (pick it with Cast at). Your weapon's mastery works on it too."]
  },
  {
    version: "0.43.2",
    title: "Flurry of Blows done right",
    items: ["A monk's Flurry of Blows is now two unarmed strikes, each your martial arts die plus Dexterity (2d6 + twice your Dex at level 1, growing at levels 5 and 11), and it's a bonus action, so you still get your attack that turn."]
  },
  {
    version: "0.43.1",
    title: "Lay on Hands done right",
    items: ["A paladin's Lay on Hands is now a pool of 5 HP per paladin level, as in the rules (25 HP at level 5), instead of a single 1d10 + level heal. Each use gives exactly what's needed and the rest stays in the pool until a long rest. Your fight button and Patch up show what's left."]
  },
  {
    version: "0.43.0",
    title: "Action Surge done right",
    items: ["A fighter's Action Surge used to cost the whole turn and only add some damage to the next swing. Now it works like the rules: it costs nothing itself, and you take two actions that turn, so you can attack twice, or attack and drink, or dodge and strike."]
  },
  {
    version: "0.42.1",
    title: "Companion rogues find openings",
    items: ["Rogue companions now add their Sneak Attack dice when they have an opening, for example when you stand in the front line beside the foe they're attacking."]
  },
  {
    version: "0.42.0",
    title: "Sneak Attack done right",
    items: [
      "Sneak Attack used to hit for only its sneak dice (1d6 at level 1), which was weaker than a plain Weapon Attack. Now it's your weapon's damage plus the sneak dice, as in the rules: a rogue's shortbow does 1d6 + Dex + 1d6 at level 1, growing every two levels. Critical hits double the sneak dice too.",
      "Also as in the rules, it needs an opening: advantage (you're hidden, your Vex weapon set it up, or the foe is down, held or stunned) or another hero standing in the front line beside the foe. The button shows up when you have one. A rogue with a shortbow can now hit, gain Vex, and Sneak Attack on the next shot."
    ]
  },
  {
    version: "0.41.0",
    title: "Bonus actions",
    items: [
      "Bonus actions no longer cost your whole turn. Rage, Second Wind, Cunning Action, a rogue's Hide, Hunter's Mark, Hex, Healing Word, Misty Step, Spiritual Weapon, Bardic Inspiration and drinking a potion each leave you your action, so you can rage and then swing, or dash back and then shoot.",
      "One bonus action a turn, used before your main action. Their buttons say \"Bonus action: you still get your action\"."
    ]
  },
  {
    version: "0.40.1",
    title: "Know your hero",
    items: [
      "Each hero card on the Party tab has a Features list: class features with uses left, your path, fighting style, weapon mastery, save features like Evasion or Aura of Protection, background and feats.",
      "Making a hero: the inventory box shows the class kit you get if you leave it empty."
    ]
  },
  {
    version: "0.40.0",
    title: "More class features",
    items: [
      "Monks get Deflect Missiles from level 3: an arrow or bolt from the back line loses 1d10 + Dexterity + monk level in damage.",
      "Fighters get Indomitable at level 9: a failed Dexterity save against a breath weapon or fireball is rerolled, once a fight.",
      "Barbarians get Brutal Critical at level 9: a critical hit with a weapon rolls one more weapon die."
    ]
  },
  {
    version: "0.39.1",
    title: "Specters and shadows",
    items: ["Two new undead. Specters (and ghosts) drain life: their touch lowers your maximum HP until a long rest. Shadows' touch chills you: −2 to attacks for the rest of the fight. Ordinary weapons do half damage to both, so bring magic, radiant spells or a magic weapon. Clerics can turn them, and they count toward Bane of the Dead."]
  },
  {
    version: "0.39.0",
    title: "Bears, boars and lizardfolk",
    items: ["Bears, wild boars and lizardfolk are now monsters of their own, so a bear fights like a bear and doesn't drop a purse of silver. Boars open with a tusk charge. Werebears count as lycanthropes, so only silver or magic hurts them fully."]
  },
  {
    version: "0.38.1",
    title: "Choose your slot",
    items: ["Spells that grow stronger with a higher slot now have a Cast at picker on their fight button, so you can choose to throw a level 3 Magic Missile or a bigger Cure Wounds when it matters. Left alone, it uses the lowest free slot as before."]
  },
  {
    version: "0.38.0",
    title: "Upcasting",
    items: [
      "When a spell uses a higher slot than it needs (because the lower ones are spent), it grows stronger, as in the rules: Magic Missile fires an extra dart per level, Fireball and Lightning Bolt add a d6, Cure Wounds a d8, Scorching Ray another ray, Sleep reaches tougher foes, and so on. The fight button tells you when a spell will be cast stronger. Healing from Patch up grows the same way.",
      "Fixed: a scroll's button didn't show how many of that scroll you carry."
    ]
  },
  {
    version: "0.37.0",
    title: "Parting swings",
    items: ["Opportunity attacks: if you step back from the front line to the back while a foe stands in the front line, it gets a parting swing at you. A rogue's Cunning Action and Misty Step get you out cleanly, and a foe that's asleep, stunned, held or knocked down can't swing."]
  },
  {
    version: "0.36.2",
    title: "Companions know their weapons",
    items: ["Martial companions now use their weapon's mastery when they hit too, so a companion fighter with a longsword leaves foes reeling and a barbarian's greataxe cleaves into the next foe."]
  },
  {
    version: "0.36.1",
    title: "Fighters and rogues train harder",
    items: ["As in the rules, fighters get an extra ability increase (or feat) at level 6 and rogues at level 10, on top of the ones everyone gets at 4 and 8."]
  },
  {
    version: "0.36.0",
    title: "Saving throws done right",
    items: [
      "Dexterity saves against breath weapons and fireballs now add proficiency for rogues, rangers, monks and bards, as in the rules.",
      "Rogues and monks get Evasion at level 7: no damage on a made Dex save and only half on a failed one. Barbarians get Danger Sense from level 2: they roll Dex saves twice and keep the better.",
      "Paladins of level 6 or more give the whole party Aura of Protection, adding their Charisma bonus to every save while they're conscious."
    ]
  },
  {
    version: "0.35.1",
    title: "A cleaner dice log",
    items: ["The Dice log no longer lists the meaningless d20 behind moves that can't fail, like dodging or changing lane, and those rolls no longer count toward natural 20s, natural 1s or the d20 average. Healing rolls show just how much they healed."]
  },
  {
    version: "0.35.0",
    title: "Dice log",
    items: ["The Journal has a Dice log: your last 30 rolls, newest first, each with what it was for, the dice, your bonus, the total and the DC, with natural 20s and 1s marked. It also shows how your d20s have averaged over the whole campaign next to the 10.5 a fair die gives, so you can see the dice aren't rigged either way."]
  },
  {
    version: "0.34.0",
    title: "More monsters",
    items: ["Six new monsters, each with its own trick. Hell hounds breathe fire. Manticores hang back and hurl tail spikes. Wyverns (a great foe) and giant scorpions sting with poison. Gelatinous cubes engulf what they hit and fear nothing. A basilisk's gaze can stiffen you into stone unless you resist."]
  },
  {
    version: "0.33.1",
    title: "Pick your weapon",
    items: ["Carrying more than one weapon? Choose the one you fight with from Fights with, under Inventory & resources on the Party tab. Your damage and weapon mastery follow it. You can switch between fights."]
  },
  {
    version: "0.33.0",
    title: "Weapons hit like weapons",
    items: [
      "A Weapon Attack now deals the weapon's own damage plus your Strength or Dexterity bonus, as in the rules, instead of the same 1d8+2 for everyone. A greataxe hits for 1d12, a greatsword for 2d6, a rapier for 1d8, a shortbow or shortsword for 1d6 and a dagger for 1d4. Spellcasters use the better of Strength and Dexterity, and monks use their martial arts die once it beats their weapon.",
      "It uses the first weapon in your pack, so put the one you fight with first. The Weapon Attack button and your hero sheet show the damage."
    ]
  },
  {
    version: "0.32.0",
    title: "Campfire talk",
    items: ["After a long rest, the next scene opens with a short campfire moment: one of your companions shares a memory, a worry, a hope or what they make of recent events, true to their backstory. Companions take turns, so each one gets a chance to open up over the campaign."]
  },
  {
    version: "0.31.0",
    title: "Weapon masteries",
    items: [
      "Fighters, barbarians, paladins, rangers and rogues now get their weapon's mastery (from the 2024 rules) when they make a Weapon Attack. It uses the first weapon in your pack.",
      "Sap (longsword, mace, spear): −2 to the foe's next attack. Vex (rapier, shortsword, shortbow): advantage on your next attack. Topple (battleaxe, maul, quarterstaff): the foe may fall prone. Cleave (greataxe): the swing carries into a second foe. Graze (greatsword): a miss still deals your modifier. Nick (dagger, scimitar): a quick off-hand strike. Slow (longbow, light crossbow): a hobbled foe can't run away.",
      "Your Weapon Attack button shows which mastery you have, and the GM knows it too."
    ]
  },
  {
    version: "0.30.0",
    title: "Spell scrolls",
    items: [
      "Spell scrolls can turn up as loot: mages, priests and cultists sometimes carry one, and great foes may guard one. Shops may sell them too, at a price.",
      "In a fight, a spellcaster who can cast spells of the scroll's level can read it to cast the spell once without using a slot. Even a cleric can read a Scroll of Fireball. The scroll crumbles afterward.",
      "Scrolls of Cure Wounds and Healing Word can also be read from Patch up between fights."
    ]
  },
  {
    version: "0.29.1",
    title: "Deeds show up",
    items: ["Fixed: the Deeds panel didn't appear in the Journal. It's there now."]
  },
  {
    version: "0.29.0",
    title: "Deeds and renown",
    items: [
      "The Journal now has Deeds: 13 pieces of renown to earn, like First Blood, Dragonslayer, Giant-Killer, Bane of the Dead, Against the Odds (win a Deadly fight), Fortune's Favorite and Back from the Dead.",
      "A deed is announced the moment you earn it and is yours for good. Deeds you earned before this update count too, from your next win or finished quest.",
      "The GM knows your renown, so now and then people who've heard of your deeds may treat you differently."
    ]
  },
  {
    version: "0.28.0",
    title: "Bosses fight back",
    items: [
      "Great foes (dragons, trolls, giants, ogres, minotaurs and the like) can shrug off a spell or stun they failed to resist: dragons twice a fight, the others once.",
      "A great foe fighting alone strikes again between your turns: once if you have one companion, twice if you have two or more. A big party can't just swarm it.",
      "Sleep now only works on foes with about 22 HP or less left, as in the rules, and Web allows a save."
    ]
  },
  {
    version: "0.27.6",
    title: "Dragons of every color",
    items: ["Dragons now come in five colors, each with its own breath. White dragons breathe freezing cold over the whole party, blue and black dragons breathe a line of lightning or acid down your front rank, green dragons leave anyone who fails poisoned, and red dragons (or a dragon of unknown color) still breathe fire. Every dragon guards a hoard."]
  },
  {
    version: "0.27.5",
    title: "Smarter companions",
    items: ["Companions now fight like their class. Barbarians rage (and hit harder), hurt fighters catch a Second Wind, clerics and paladins open a fight with Bless, paladins smite big foes, and wizards, sorcerers, druids and clerics hit a crowd of three or more with their biggest area spell, once per fight."]
  },
  {
    version: "0.27.4",
    title: "Weather in fights and the whole fight log",
    items: [
      "Weather matters outdoors. In thick fog, archers can't pick out your back line and go for whoever is in front. In a thunderstorm, Call Lightning deals an extra d10.",
      "You can read back the whole fight, round by round, during the fight and after it ends.",
      "Fixed: an Abjurer's Arcane Ward vanished as soon as you took your first action."
    ]
  },
  {
    version: "0.27.3",
    title: "Bring a torch",
    items: ["Darkness now matters in fights. Underground, or outdoors at night, if nobody in the party carries a torch, lantern or candle, heroes without darkvision fight half-blind (−2 to hit). Elves, dwarves, gnomes, half-orcs, half-elves and tieflings see fine."]
  },
  {
    version: "0.27.2",
    title: "How dangerous is this fight?",
    items: ["The fight header now says how the foes measure up against your party: Easy, Fair, Hard or Deadly. A Deadly fight is a good moment to think about running."]
  },
  {
    version: "0.27.1",
    title: "Four tougher foes",
    items: [
      "Werewolves take half damage from ordinary weapons, so bring silver or magic. Vampire spawn heal 10 a turn and feed on their bites unless radiant magic (Sacred Flame, Guiding Bolt, Divine Smite, Spirit Guardians) sears them. Bandit captains lead the band and hit hard. Ettins have two heads and can never be caught off guard.",
      "Vampire spawn, ettins and bandit captains sometimes carry a magic item."
    ]
  },
  {
    version: "0.27.0",
    title: "Revivify",
    items: [
      "Death can be undone, but only just. Right after a fight, a cleric of level 5 (or paladin of level 9) can call back someone who has just died, for a 3rd-level slot and a diamond or 300 gp. Once you make your next move, the chance is gone.",
      "It works for your own hero too, if a companion can cast it. The offer shows on the fallen screen and on the Party sheet, and shops now list a diamond at 300 gp."
    ]
  },
  {
    version: "0.26.4",
    title: "New spells",
    items: [
      "Clerics gain Spiritual Weapon (2nd level) and Spirit Guardians (3rd). Bards gain Hypnotic Pattern (3rd), which dazes every foe that fails its save until something hits it. Sorcerers gain Lightning Bolt (3rd), and Rangers gain Spike Growth (2nd).",
      "Clearer help on Hide, Reckless Attack and Wild Shape when you hover them."
    ]
  },
  {
    version: "0.26.3",
    title: "Skills and saves on the Party sheet",
    items: ["Each hero card has a new Skills and saves section, listing every skill and saving throw with the hero's bonus. Trained ones are marked with a dot."]
  },
  {
    version: "0.26.2",
    title: "Backgrounds",
    items: [
      "New heroes can have a background (Acolyte, Criminal, Folk Hero, Noble, Sage, Soldier, Outlander, Charlatan, Entertainer or Guild Artisan). Each one adds two skills, and the GM knows who your hero was before adventuring.",
      "Fixed: editing a hero without touching the ability scores no longer fails."
    ]
  },
  {
    version: "0.26.1",
    title: "Ambushes and Counterspell",
    items: [
      "Ambushes: if your last roll was a successful Stealth check and a fight starts right after, your foes are caught off guard and lose their first turn. That pairs well with an Assassin.",
      "Counterspell: a Wizard, Sorcerer or Warlock of level 5 or more snuffs out an enemy mage's fireball, spending a 3rd-level slot.",
      "Obsidian: hero notes now list each hero's path, fighting style and feats."
    ]
  },
  {
    version: "0.26.0",
    title: "Feats, fighting styles and greater potions",
    items: [
      "Feats: at levels 4 and 8 you can take a feat instead of the two ability points. Tough gives +2 HP per level, Alert +5 initiative, War Caster steadier concentration, Savage Attacker rolls weapon damage twice and keeps the higher, and Resilient gives +1 Constitution and better Constitution saves.",
      "Fighting styles: fighters choose one at level 1, and paladins and rangers at level 2. Defense gives +1 AC, Dueling +2 damage and Archery +2 to hit. Companions pick their own.",
      "Potions of greater healing (4d4+4) can turn up on great foes, cost 150 gp in shops, and can be drunk in a fight or from Patch up."
    ]
  },
  {
    version: "0.25.0",
    title: "Subclasses",
    items: [
      "At level 3 every hero takes a path. Each class has two to choose from, and each path has its own feature. Pick yours on the Party sheet. Companions choose their own.",
      "Fighter: Champion or Battle Master. Rogue: Assassin or Thief. Wizard: Evocation or Abjuration. Cleric: Life or War. Paladin: Devotion or Vengeance. Ranger: Hunter or Gloom Stalker. Barbarian: Berserker or Bear Totem. Bard: Lore or Valor. Druid: Moon or Land. Monk: Open Hand or Shadow. Sorcerer: Draconic or Wild Magic. Warlock: Fiend or Archfey.",
      "The GM knows your path, and your downloaded sheet shows it.",
      "Fixed: a long rest no longer throws away an ability increase you hadn't spent yet, and HP lost to a wight's drain now comes back after a long rest as it should."
    ]
  },
  {
    version: "0.24.9",
    title: "Bigger beasts for druids",
    items: ["Wild Shape grows with the druid: a wolf at first (11 HP, 2d4+2), a black bear from level 4 (19 HP, 2d6+2) and a brown bear from level 8 (34 HP, 2d6+4)."]
  },
  {
    version: "0.24.8",
    title: "After-fight summary",
    items: ["When a fight ends, the banner now sums it up: how many rounds it took, how much damage each of your party dealt, any critical hits, and what you found on the fallen."]
  },
  {
    version: "0.24.7",
    title: "Champions and reckless barbarians",
    items: ["Fighters crit on a natural 19 or 20 from level 3 (Improved Critical).", "From level 2, Barbarians can make a Reckless Attack: a weapon attack with advantage, but foes get +2 to hit you until your next turn."]
  },
  {
    version: "0.24.6",
    title: "Rogues can hide",
    items: ["From level 2, a Rogue's Cunning Action can Hide: roll Stealth against 13. While hidden, foes go after someone else, and your next attack has advantage (two dice, keep the best). Attacking gives you away."]
  },
  {
    version: "0.24.5",
    title: "Enemy spellcasters",
    items: ["Two new foes cast spells. Mages hang back, open with a fireball over the whole party (a quick dodge halves it) and then throw fire bolts. Priests heal their hurt allies twice a fight, so strike them first.", "Mixed groups get clear names: \"Battle with a Priest and Orcs\", with Orc 1 and Orc 2 numbered but the priest left as just Priest. A lone survivor \"throws down its weapon and surrenders\"."]
  },
  {
    version: "0.24.4",
    title: "Ambient sound",
    items: ["New in Settings, under Reading and sound: Ambient sound. It plays quiet background sound that follows the scene: rain and thunder from the day's weather, wind on cold days, a crackling fire in inns and camps, crickets on clear nights, and drips in caves and dungeons.", "Rain sounds muffled when you're indoors. It's off unless you switch it on."]
  },
  {
    version: "0.24.3",
    title: "New monsters: fixes",
    items: ["Fixed: losing to one of the new monsters said \"the bandits strip the fallen\". Each monster now has its own fate (veterans take captives, the rest show no mercy).", "Fight names read properly: \"Battle with Wolves\" (not \"Wolfs\"), and \"Battle with an Orc\" when there's only one."]
  },
  {
    version: "0.24.2",
    title: "Seven new monsters",
    items: ["The GM can now send gnolls, ghouls, harpies, veterans, gargoyles, mimics and minotaurs at you, each with its own trick:", "Ghoul claws can paralyze (elves are immune). Harpies swoop past your front line. Gargoyles take half damage from ordinary weapons, so magic weapons and spells shine. Mimics stick to whoever they hit. A minotaur's first hit is a charging gore.", "Minotaurs and mimics sometimes guard a magic item, and Foes faced in the Journal notes each trick once you've met them."]
  },
  {
    version: "0.24.1",
    title: "Number keys in fights, AC with magic",
    items: ["In a fight, press 1 to 9 to pick an action. The number shows on each button, and keys are ignored while you're typing.", "The status strip and Party tab now show your AC with magic armor, rings and cloaks included. Hover it on the Party tab to see the split."]
  },
  {
    version: "0.24.0",
    title: "Your magic weapon really hits harder",
    items: ["Fixed: your own Weapon Attack ignored a magic weapon's damage bonus (only to-hit counted). It now uses the full bonus, and the attack button shows the real damage, such as 1d8+3 with a +1 longsword."]
  },
  {
    version: "0.23.9",
    title: "Companions cast their cantrips",
    items: ["Spellcasting companions now fight with their own cantrips (\"Bryn hits the Troll with Fire Bolt\"), and fire from a companion stops a troll from regenerating, just like yours does.", "The shield tooltip no longer promises +2 AC for any shield you pick up. Your AC already counts the gear you started with."]
  },
  {
    version: "0.23.8",
    title: "Magic items",
    items: ["Magic gear in your pack now counts in fights. A +1 longsword adds to hit and damage, +1 armor or a shield adds AC, and a cloak or ring of protection adds +1 AC. Hover the item to see what it does.", "Trolls, giants, wights and ogres sometimes carry one, and a dragon's hoard always does. Items the GM hands out work too, and your hero sheet shows the AC with magic included."]
  },
  {
    version: "0.23.7",
    title: "Patch up between fights",
    items: ["When someone is hurt, the Party tab now has a Patch up box. Drink a potion, or have a healer cast Cure Wounds or Healing Word, or use Lay on Hands, without taking a rest.", "It costs the same as in a fight (a spell slot, a use, or the potion), and the story log notes who healed whom."]
  },
  {
    version: "0.23.6",
    title: "Cleaner fight wording",
    items: ["Fight results addressed to you now read correctly (\"you lose concentration\", \"you recover 4 HP\", \"you become a wolf\") instead of \"you loses\" and similar slips."]
  },
  {
    version: "0.23.5",
    title: "Concentration",
    items: ["Lasting spells (Bless, Hex, Hunter's Mark, Web, Faerie Fire, Confusion) now need concentration, as in the rules. You hold one at a time, and casting another ends the first.", "A hard hit calls for a Constitution save to keep the spell, and dropping to 0 HP ends it. The fight panel shows \"Holding Bless\" under whoever is concentrating."]
  },
  {
    version: "0.23.4",
    title: "The GM knows your class features",
    items: ["The Game Master now sees each hero's class features and how many uses are left (Rage, Lay on Hands, Wild Shape and the rest), so the story can honor them, and won't let you use one you've spent."]
  },
  {
    version: "0.23.3",
    title: "Agonizing Blast",
    items: ["From level 2, a Warlock's Eldritch Blast adds their Charisma bonus to its damage, the invocation nearly every warlock takes."]
  },
  {
    version: "0.23.2",
    title: "Wild Shape",
    items: ["From level 2, Druids can Wild Shape into a wolf twice per short rest. Hits come off the wolf's 11 HP first, the wolf bites for 2d4+2, and when the wolf falls the druid is left standing."]
  },
  {
    version: "0.23.1",
    title: "Destroy Undead",
    items: ["From level 5, skeletons and zombies that fail to resist a Cleric's Turn Undead crumble to dust instead of running."]
  },
  {
    version: "0.23.0",
    title: "Stunning Strike",
    items: ["From level 5, a Monk's Flurry of Blows can stun: a foe that fails its save loses its next turn."]
  },
  {
    version: "0.22.9",
    title: "Font of Inspiration",
    items: ["From level 5, a Bard's Bardic Inspiration comes back on a short rest as well as a long one."]
  },
  {
    version: "0.22.8",
    title: "Uncanny Dodge",
    items: ["From level 5, Rogues halve the first hit that lands on them each round."]
  },
  {
    version: "0.22.7",
    title: "Clearer fight log",
    items: ["In the fight log, a hit now comes before its after-effects (a spider's poison, a wight's drain), so the log reads in order."]
  },
  {
    version: "0.22.6",
    title: "What's new at this level",
    items: ["Level-up notes now say what each hero unlocked, for example \"New: Divine Smite, 1st-level spell slots.\" or \"New: Extra Attack.\""]
  },
  {
    version: "0.22.5",
    title: "Song of Rest",
    items: ["With a Bard of level 2 or higher in the party, everyone who spends hit dice on a short rest heals an extra 1d6."]
  },
  {
    version: "0.22.4",
    title: "Arcane Recovery",
    items: ["Wizards now get some spell slots back on their first short rest after a long rest (Arcane Recovery): slots adding up to half their level, rounded up."]
  },
  {
    version: "0.22.3",
    title: "Turn Undead",
    items: ["From level 2, Clerics can Turn Undead once per short rest: every skeleton, zombie and wight that fails a Wisdom save flees the fight."]
  },
  {
    version: "0.22.2",
    title: "Catch your breath",
    items: ["A short rest now gives back what the rules say it does: a Fighter's Second Wind and Action Surge, a Monk's Flurry of Blows, and a Warlock's pact spell slots."]
  },
  {
    version: "0.22.1",
    title: "Badges in battle",
    items: ["Your party's class badges now show on their cards in fights too."]
  },
  {
    version: "0.22.0",
    title: "The back lane isn't safe",
    items: ["Goblin archers, kobold slingers and rock-throwing hill giants now aim past your front line at whoever looks weakest. Brutes still fight whoever stands in front."]
  },
  {
    version: "0.21.9",
    title: "Class badges",
    items: ["Each class has its own colored badge (an axe for Barbarians, a flame for Sorcerers, and so on) on party cards and in the hero library, so a party reads at a glance."]
  },
  {
    version: "0.21.8",
    title: "Day and weather at a glance",
    items: ["The status bar above the story now shows the day, time of day and weather next to your location."]
  },
  {
    version: "0.21.7",
    title: "Life drain",
    items: ["A wight's blow now also drains life: the victim's maximum HP drops by the damage taken until their next long rest. Foes faced notes it."]
  },
  {
    version: "0.21.6",
    title: "Companions who heal",
    items: [
      "Companions with healing magic (Clerics, Druids, Bards, Paladins and Rangers) now spend a spell slot to heal a friend who drops below half health in a fight, instead of just attacking.",
      "Kobolds fight in packs too."
    ]
  },
  {
    version: "0.21.5",
    title: "Monsters with tricks",
    items: [
      "Wolves hunt better while a packmate stands, giant spiders' bites poison, zombies can stagger on after a killing blow (only a critical hit is sure to finish one), and young dragons breathe fire over the whole party, then need a moment to recharge.",
      "Foes faced notes each trick once you've met the monster."
    ]
  },
  {
    version: "0.21.4",
    title: "Trolls regenerate",
    items: ["Trolls now regain 10 hit points at the start of each of their turns, unless fire burned them since their last turn: Fire Bolt, Produce Flame, Scorching Ray, Burning Hands or Fireball. Foes faced remembers the trick once you've met one."]
  },
  {
    version: "0.21.3",
    title: "Not yet",
    items: ["A dice check no longer locks the whole app. Press \"Not yet\" (or Esc) to check your Journal, Party sheet or another campaign first; a bar keeps the check waiting until you're ready to roll."]
  },
  {
    version: "0.21.2",
    title: "Know what you're picking",
    items: ["When you make a hero, each ancestry and class now has a one-line note: ability bonuses, darkvision, and what the class is good at."]
  },
  {
    version: "0.21.1",
    title: "All twelve classes",
    items: [
      "Four more classes, for all twelve from the Player's Handbook. Sorcerers wield fire and force, Warlocks have Eldritch Blast, Hex and a few powerful pact slots, Druids call moonbeams and lightning and heal, and Monks strike fast with a Flurry of Blows.",
      "Fixed: spellcasters now attack with their casting ability (Wizards with Intelligence, Clerics and Druids with Wisdom, Bards, Sorcerers and Warlocks with Charisma) instead of Strength. A Wizard's Fire Bolt hits much more often."
    ]
  },
  {
    version: "0.21.0",
    title: "Barbarians and Paladins",
    items: [
      "Two new classes. Barbarians (d12 hit dice) can Rage twice per long rest: +2 weapon damage and half damage from blows for the rest of the fight. Paladins wear heavy armor, heal with Lay on Hands, and from level 2 spend spell slots on Divine Smite, Cure Wounds and Bless.",
      "Both get Extra Attack at level 5.",
      "Fixed: the proficiency bonus now rises to +4 at level 9, as in the rules.",
      "Condition notes now say that poison, fear and exhaustion also mean disadvantage on checks, and how each one ends."
    ]
  },
  {
    version: "0.20.9",
    title: "More ancestries",
    items: ["Heroes can now be Half-Elves, Half-Orcs, Gnomes, Tieflings or Dragonborn, with their Player's Handbook ability bonuses and speed. Half-Elves, Half-Orcs, Gnomes and Tieflings see in the dark, and companions who join can be any of them too."]
  },
  {
    version: "0.20.8",
    title: "Your turn",
    items: ["If you switch to another window while the GM writes, Tavernlight's title changes to \"● Your turn\" when the reply is ready, so you can see it in the taskbar."]
  },
  {
    version: "0.20.7",
    title: "Hero sheets",
    items: ["Each party card in the Party drawer has a Download sheet link: the character's sheet as a file, with abilities and modifiers, skills, spells and slots, inventory and backstory. Handy to print or keep beside you."]
  },
  {
    version: "0.20.6",
    title: "Group stealth",
    items: ["Sneaking with companions is now a group check, as in the rules: everyone rolls Stealth, and it works if at least half the party passes. The roll result shows each companion's roll."]
  },
  {
    version: "0.20.5",
    title: "Quiet dice",
    items: ["Settings has a Dice sound switch: turn off the clatter of the dice while keeping everything else."]
  },
  {
    version: "0.20.4",
    title: "Foes faced",
    items: ["The Journal keeps your own monster notes: every kind of foe you've met, how many you beat and how many ran or surrendered. Beat two of a kind and you learn roughly how tough they are."]
  },
  {
    version: "0.20.3",
    title: "A shorter What's new",
    items: ["After a big update, What's new shows the latest eight changes in full and lists the rest by name, with a button to read them all."]
  },
  {
    version: "0.20.2",
    title: "Light and dark",
    items: ["The GM now knows who in the party has darkvision (elves and dwarves) and what light you carry, such as torches and lanterns. Wander into the dark without either and you won't see much."]
  },
  {
    version: "0.20.1",
    title: "Tally in the vault",
    items: ["Each campaign's page in your Obsidian vault now has an \"Adventure so far\" table: moves, fights, foes, natural 20s and 1s, and coin found."]
  },
  {
    version: "0.20.0",
    title: "Surrender",
    items: ["When beaten people lose their nerve (bandits, cultists, guards, goblins and the like), they may throw down their weapons and surrender instead of running. Now you decide what to do with your prisoners. Beasts and monsters still just run."]
  },
  {
    version: "0.19.9",
    title: "Read the enemy",
    items: ["Like a GM behind the screen, the fight no longer shows enemies' hit points and armor class. You see how hurt they look instead: Unhurt, Hurt, Bloodied, Near death or Down. Your party's numbers are still shown."]
  },
  {
    version: "0.19.8",
    title: "Shake it off",
    items: ["A short rest now lets passing conditions wear off: poisoned, frightened, charmed and prone. Exhaustion still needs a long rest."]
  },
  {
    version: "0.19.7",
    title: "Sleep matters",
    items: ["Push on through a whole day and night without a long rest and the party becomes exhausted: disadvantage on checks and -2 to attacks until you take a long rest. Older saves start counting from today."]
  },
  {
    version: "0.19.6",
    title: "Disadvantage",
    items: [
      "Being poisoned, frightened or exhausted now gives disadvantage on checks outside fights: two d20s, keep the lower. A companion's help cancels it out, just as in the rules.",
      "The dice check says when you have advantage or disadvantage and why, and the roll result notes it too."
    ]
  },
  {
    version: "0.19.5",
    title: "A helping hand",
    items: ["Name a companion who helps (\"Mara helps me lift the gate\") and, if the GM asks for a roll, you roll with advantage, like the Help action at a real table. It doesn't use up your Inspiration."]
  },
  {
    version: "0.19.4",
    title: "Roll your own dice",
    items: ["Like rolling real dice? Every dice check now has \"I rolled my own dice\": type in what your dice show, one box per die, and the game uses your numbers. Once you choose it, the boxes open by themselves on later checks until you pick \"Let the app roll\"."]
  },
  {
    version: "0.19.3",
    title: "Dangerous roads",
    items: ["Setting out on a journey now makes the GM roll for wandering trouble, like a real table: 18 or more on a d20 by day, 16 or more at night. You see the roll, and if trouble comes, the GM brings it in on the way."]
  },
  {
    version: "0.19.2",
    title: "Sharp eyes",
    items: ["The GM now knows each party member's passive Perception and uses it like a real table: sharp-eyed heroes notice ambushes, traps and secret doors without a roll, and everyone else has to search."]
  },
  {
    version: "0.19.1",
    title: "Restore a backup",
    items: ["Settings lists your daily backups. Choose one and, the next time Tavernlight starts, it replaces your save. Your current save is copied into the backups folder first, so nothing is lost."]
  },
  {
    version: "0.19.0",
    title: "Daily backups",
    items: ["Your save is now copied once a day into the data\\backups folder, and the last seven days are kept. If something ever goes wrong, you lose at most a day."]
  },
  {
    version: "0.18.9",
    title: "Adventure so far",
    items: ["The Journal shows your adventure in numbers: moves made, fights won and fled, foes defeated, natural 20s and 1s, and coin found."]
  },
  {
    version: "0.18.8",
    title: "Story text size",
    items: ["Settings has a new Reading section: make the story text smaller, larger or largest. Your choice is remembered."]
  },
  {
    version: "0.18.7",
    title: "No wasted heals",
    items: ["Second Wind and healing potions are only offered once you've actually taken damage, so a use can't be wasted at full health."]
  },
  {
    version: "0.18.6",
    title: "Potions in a fight",
    items: [
      "With a healing potion in your pack, fights offer Drink Healing Potion whenever you are hurt: 2d4+2 HP back, and the chip shows how many you have left.",
      "Potions found on beaten foes now stack with the ones you started with."
    ]
  },
  {
    version: "0.18.5",
    title: "Repeat your last move",
    items: ["Press the up arrow in an empty action box to bring back your last move, ready to tweak and send again."]
  },
  {
    version: "0.18.4",
    title: "Spoils of battle",
    items: ["Win a fight and you search the fallen: bandits carry silver, ogres gold, goblins copper, and people sometimes carry a potion of healing. It goes straight into your pack. Beasts and the mindless dead carry nothing, and foes who ran took their purses with them."]
  },
  {
    version: "0.18.3",
    title: "Search the story",
    items: ["The Journal has a search box: type a name, place or clue to find where it came up, who said it and on which turn."]
  },
  {
    version: "0.18.2",
    title: "Enemies can lose their nerve",
    items: [
      "Once half of the enemies are down, the rest test their nerve once. If it breaks, they flee and you win the fight. Skeletons, zombies and wights never run.",
      "How to play now covers fights and keeping watch."
    ]
  },
  {
    version: "0.18.1",
    title: "Keeping watch",
    items: ["When a rest in the wild is broken, whoever has the sharpest eyes is on watch and rolls Perception. Spot it and the party is up and ready; miss it and trouble reaches the camp first."]
  },
  {
    version: "0.18.0",
    title: "Download your story",
    items: [
      "Settings has a new Download story button: the whole tale as a readable file, with the party, the story so far, and every turn in order.",
      "Fixed: downloading a campaign whose name uses accents or another alphabet no longer fails."
    ]
  },
  {
    version: "0.17.9",
    title: "Weather",
    items: ["Each day has its own weather (clear, fog, rain, the odd storm). The GM uses it outdoors, and the Journal shows it next to the time."]
  },
  {
    version: "0.17.8",
    title: "Type ahead",
    items: ["You can type your next move while the GM is still writing, then press Send once the turn is done."]
  },
  {
    version: "0.17.7",
    title: "My notes",
    items: ["The Journal has a private notepad for each campaign: clues, names, plans. The GM never sees it."]
  },
  {
    version: "0.17.6",
    title: "One window at a time",
    items: ["A dice check left waiting from your last session now waits until you close this window."]
  },
  {
    version: "0.17.5",
    title: "New slots right away",
    items: ["Spell slots you gain by leveling up are ready immediately instead of after your next long rest."]
  },
  {
    version: "0.17.4",
    title: "Use a bigger slot",
    items: ["In fights, a spell whose own slots are used up can be cast with a higher-level slot, like in D&D."]
  },
  {
    version: "0.17.3",
    title: "High-level spells",
    items: ["New spells for levels 7 to 9: Ice Storm and Cone of Cold (Wizard), Guardian of Faith and Mass Cure Wounds (Cleric), Confusion and Mass Cure Wounds (Bard), Lightning Arrow (Ranger). Mass Cure Wounds heals the whole party at once."]
  },
  {
    version: "0.17.2",
    title: "Bigger foes",
    items: ["Owlbears, wights, trolls, hill giants and young dragons can appear, but only once your party is strong enough to face them."]
  },
  {
    version: "0.17.1",
    title: "Stronger with levels",
    items: [
      "Cantrips like Fire Bolt and Sacred Flame roll two damage dice from level 5.",
      "A natural 20 rolled with Inspiration in a fight now counts as a critical hit."
    ]
  },
  {
    version: "0.17.0",
    title: "Levels 6 to 10",
    items: [
      "Long campaigns keep growing up to level 10 (two milestones per level after 5).",
      "Spellcasters gain 4th- and 5th-level spell slots by the Player's Handbook tables, and you choose a second ability increase at level 8."
    ]
  },
  {
    version: "0.16.6",
    title: "Your saves are backed up",
    items: ["Before an update changes your save file's format, the game keeps a copy of the old one beside it (tavernlight.before-v12.db)."]
  },
  {
    version: "0.16.5",
    title: "What does this spell do?",
    items: ["On the Party sheet, hover any action or spell to see what it does, straight from the game's rules."]
  },
  {
    version: "0.16.4",
    title: "See what the rules did",
    items: ["Under the story you now see this turn's results: damage taken, spell slots spent, quests started, level-ups and more."]
  },
  {
    version: "0.16.3",
    title: "Your scores, your way",
    items: [
      "When you create a hero you can arrange the standard set (15, 14, 13, 12, 10, 8) or roll 4d6 and drop the lowest, once. Recommended scores are still the default.",
      "Companions keep their own voice when they speak."
    ]
  },
  {
    version: "0.16.2",
    title: "Keep out of my game",
    items: ["In the Journal, list anything you don't want in your story (spiders, harm to animals…). The GM will never include it."]
  },
  {
    version: "0.16.1",
    title: "Fair prices",
    items: [
      "When you buy or sell, the GM uses the Player's Handbook price list, so a healing potion costs about 50 gp every time.",
      "The Story so far shows the latest five entries, with a button to show them all."
    ]
  },
  {
    version: "0.16.0",
    title: "The world keeps going",
    items: ["When a new day begins, the GM shows that the world moved on overnight: NPCs act on their own goals, news spreads, and old deeds come back around."]
  },
  {
    version: "0.15.5",
    title: "Fewer phantom rewards",
    items: ["If the AI fills several boxes with the same throwaway sentence, it's ignored instead of becoming a fake quest, Inspiration or companion."]
  },
  {
    version: "0.15.4",
    title: "No double damage",
    items: ["An injury or spell the GM only mentions again on a later turn is no longer counted twice."]
  },
  {
    version: "0.15.3",
    title: "How to play",
    items: ["A plain-words guide to dice checks, Inspiration, danger, rests, conditions, companions and more. Open it with the ? button at the top."]
  },
  {
    version: "0.15.2",
    title: "Small fixes",
    items: [
      "The Journal map now waits until you've been to two places.",
      "This \"What's new\" window, so you never miss a feature after updating."
    ]
  },
  {
    version: "0.15.1",
    title: "Your level 4 choice",
    items: [
      "At level 4 you choose your ability increase on the Party sheet: +2 to one ability or +1 to two.",
      "The Party sheet shows every character in full; cards were squashed when you had companions."
    ]
  },
  {
    version: "0.15.0",
    title: "More monsters",
    items: ["Ten more monster types: guards, thugs, kobolds, orcs, hobgoblins, bugbears, zombies, giant rats, giant spiders and dire wolves. Each has its own fate if it beats you."]
  },
  {
    version: "0.14.1",
    title: "Companions and risky rests",
    items: [
      "An NPC who is friendly or loyal to you can join the party (up to 4). Companions can leave too.",
      "A long rest outside an inn, town or other safe place has a 1-in-6 chance of being interrupted."
    ]
  },
  {
    version: "0.13.0",
    title: "World clock",
    items: ["The game keeps the day and time of day. The GM always knows when it is; a long rest wakes you next morning."]
  },
  {
    version: "0.12.3",
    title: "Conditions you can see",
    items: [
      "Conditions like Poisoned or Prone show on the Party sheet; hover to see what they do. They count in fights too.",
      "Adventure campaigns have a Plot pull setting in the Journal: Loose, Normal or Firm."
    ]
  },
  {
    version: "0.12.0",
    title: "Inspiration",
    items: ["The GM can award Inspiration for great roleplay. Spend it on a dice check to roll two d20s and keep the higher."]
  },
  {
    version: "0.11.0",
    title: "The GM remembers",
    items: [
      "Older events are summarized into a Story so far that the GM reads every turn, so long campaigns aren't forgotten. It's in the Journal and your vault."
    ]
  },
  {
    version: "0.10.0",
    title: "Danger is real",
    items: [
      "Outside fights, falls, traps and poison cost rolled hit points, and potions heal.",
      "At 0 HP you are unconscious: a companion may stabilise you, otherwise death saves decide."
    ]
  },
  {
    version: "0.9.0",
    title: "Spells follow the rules",
    items: ["Outside fights the GM knows your spells and slots, and casting spends a slot. Long rests refill them."]
  },
  {
    version: "0.8.0",
    title: "Map",
    items: ["The Journal draws the places you've been and the roads between them."]
  },
  {
    version: "0.7.0",
    title: "NPCs remember you",
    items: ["Characters remember how they feel about you and why. The Journal lists the people you've met."]
  },
  {
    version: "0.6.0",
    title: "Previously on…",
    items: ["Come back after a break and a short recap of your last session greets you."]
  },
  {
    version: "0.5.0",
    title: "Quests and levels",
    items: ["The GM starts and completes quests from the story, and finishing them levels your party up."]
  },
  {
    version: "0.4.0",
    title: "Published adventures",
    items: ["Mark an adventure PDF in Lore, then start a campaign from it. The GM follows its story but lets you roam."]
  },
  {
    version: "0.3.0",
    title: "A fairer GM",
    items: ["Fewer pointless dice checks, failures that change the situation instead of dead ends, and less repetitive wording."]
  }
];

function parts(version: string): number[] {
  return version.split(".").map((part) => Number(part) || 0);
}

export function newer(a: string, b: string): boolean {
  const [x, y] = [parts(a), parts(b)];
  for (let index = 0; index < Math.max(x.length, y.length); index++) {
    const diff = (x[index] ?? 0) - (y[index] ?? 0);
    if (diff !== 0) return diff > 0;
  }
  return false;
}

/** Entries the player hasn't seen yet, newest first. */
export function unseen(seen: string): ChangelogEntry[] {
  return CHANGELOG.filter((entry) => newer(entry.version, seen));
}
