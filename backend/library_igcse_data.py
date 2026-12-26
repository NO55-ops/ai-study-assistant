"""Cambridge IGCSE subject catalogue for the shared Freebuff Library.

Topic slugs and titles from PR #6 are preserved. Each topic adds revision
notes, key facts, worked examples, exam tips, common mistakes, flashcards and
practice questions so the existing Library workflow can open and study it.
"""

SYLLABUS_NOTE = (
    "Draft revision guidance aligned to the Cambridge IGCSE syllabus structure. "
    "Confirm exact coverage against the official Cambridge syllabus for your exam series."
)


def _topic(slug, title, summary, notes, facts, examples, tips, mistakes, cards, questions):
    return {
        "id": slug,
        "slug": slug,
        "title": title,
        "status": "published",
        "summary": summary,
        "syllabus_note": SYLLABUS_NOTE,
        "notes": [{"heading": heading, "content": list(content)} for heading, content in notes],
        "formulae": list(facts),
        "worked_examples": [
            {"question": question, "steps": list(steps), "answer": answer}
            for question, steps, answer in examples
        ],
        "exam_tips": list(tips),
        "common_mistakes": list(mistakes),
        "flashcards": [{"front": front, "back": back} for front, back in cards],
        "practice_questions": [
            {
                "question": question,
                "options": list(options),
                "correct_answer": correct_answer,
                "answer": answer,
                "explanation": explanation,
            }
            for question, options, correct_answer, answer, explanation in questions
        ],
    }


def _subject(slug, name, code, description, topics):
    return {
        "id": slug,
        "slug": slug,
        "name": name,
        "code": code,
        "status": "published",
        "description": description,
        "topics": list(topics),
    }


IGCSE_SUBJECTS = [
    _subject(
        "english-language-0500",
        "English Language (0500)",
        "0500",
        "Cambridge IGCSE English Language (0500): reading comprehension, analysis of writer's effects, summary and directed writing, and descriptive or narrative composition.",
        [
            _topic(
                "reading-comprehension",
                "Reading comprehension",
                "Identify explicit and implicit meanings, distinguish fact from opinion, infer attitudes, and support interpretations with precise textual evidence.",
                [
                    ("Reading for meaning", [
                        "Read the whole passage once for the gist before you look at the questions.",
                        "Track who is speaking and how their attitude changes across the passage.",
                        "Separate explicit information, which is stated directly, from implicit meaning, which you must infer from clues.",
                    ]),
                    ("Building strong answers", [
                        "Answer in your own words where possible, but keep essential names, technical terms and numbers exactly as they appear.",
                        "Support every inference with a short quotation or line reference, then explain what the evidence suggests.",
                        "Match the length of your answer to the marks and any word limit in the question.",
                    ]),
                ],
                [
                    "Explicit meaning is information stated directly in the text.",
                    "Implicit meaning is an idea the reader must infer from clues.",
                    "A fact can be checked or proved; an opinion is a belief or judgement.",
                    "A short, precise quotation proves a point better than a long copied sentence.",
                    "'Identify' needs a brief answer; 'explain' needs a point plus a reason or effect.",
                ],
                [
                    (
                        "The narrator says the town 'wore its silence like a coat'. What impression of the town does this create? [2]",
                        [
                            "Identify the comparison: silence is compared to a coat that surrounds and wraps the town.",
                            "Explain the impression: the town feels very quiet, enclosed and perhaps guarded or lonely.",
                            "Link the effect to the evidence: 'wore ... like a coat' suggests the silence is constant and surrounds daily life.",
                        ],
                        "The town feels deeply quiet and enclosed; the silence seems constant and protective or isolating.",
                    ),
                    (
                        "A student writes: 'The writer clearly hates the new road.' Explain why this claim is too strong. [1]",
                        [
                            "Check the passage: the writer calls the road 'noisy and unnecessary' rather than saying they hate it.",
                            "Distinguish opinion from fact: 'hates' exaggerates the writer's attitude.",
                            "Offer a precise alternative: the writer is critical of the road.",
                        ],
                        "It exaggerates the writer's view; the writer is critical because the road is noisy and unnecessary.",
                    ),
                ],
                [
                    "Skim the questions first so you know what to look for while reading.",
                    "Quote only the words needed to prove your point.",
                    "For inference questions, use the pattern: clue + what it suggests.",
                ],
                [
                    "Copying long chunks of the passage instead of selecting a precise phrase.",
                    "Giving personal opinion instead of evidence from the text.",
                    "Mixing up fact and opinion when the question asks you to distinguish them.",
                ],
                [
                    ("What is implicit meaning?", "An idea suggested by clues rather than stated directly."),
                    ("How do you support an inference?", "Use a short quotation or line reference and explain how it proves your point."),
                    ("What is the difference between fact and opinion?", "A fact can be checked or proved; an opinion is a belief or judgement."),
                    ("What does an 'explain' question need?", "A point plus a reason or effect, usually supported by evidence."),
                ],
                [
                    (
                        "'The rain hammered against the roof.' Which technique is used?",
                        ["Simile", "Metaphor", "Alliteration", "Onomatopoeia"],
                        "B",
                        "Metaphor",
                        "The rain is described as 'hammering' without using 'like' or 'as', so the comparison is a metaphor.",
                    ),
                    (
                        "Which sentence is an opinion rather than a fact?",
                        [
                            "The library opened in 1998.",
                            "The library has three floors.",
                            "The library is far too noisy.",
                            "The library closes at 6 p.m.",
                        ],
                        "C",
                        "The library is far too noisy.",
                        "'Far too noisy' is a judgement; dates, numbers and opening times can be checked.",
                    ),
                    (
                        "A question asks: 'What does the writer suggest about the crowd's mood on line 12?' What must your answer include?",
                        [
                            "A summary of the whole article",
                            "A line reference or short quotation plus an interpretation",
                            "Only your personal opinion",
                            "A list of every adjective in line 12",
                        ],
                        "B",
                        "A line reference or short quotation plus an interpretation",
                        "Inference answers need textual evidence and an explanation of what it suggests.",
                    ),
                ],
            ),
            _topic(
                "writer-effects",
                "Writer's effects and language analysis",
                "Analyse how vocabulary, imagery, sentence structure and tone shape meaning and influence the reader.",
                [
                    ("What to analyse", [
                        "Word choice: look for words with strong connotations that shape how the reader feels.",
                        "Imagery: metaphors, similes and personification create pictures and comparisons.",
                        "Structure and sound: short sentences can build tension, while repetition or alliteration can emphasise an idea.",
                        "Tone: identify the writer's attitude, such as critical, amused, urgent or sympathetic.",
                    ]),
                    ("Writing a strong analysis", [
                        "Name a technique only when it helps you explain the effect.",
                        "Explain the effect on meaning or the reader, not just the label of the technique.",
                        "Use the pattern: quotation, technique, meaning or effect, and reader response.",
                    ]),
                ],
                [
                    "Connotation is the feeling or association a word carries beyond its literal meaning.",
                    "A simile compares using 'like' or 'as'; a metaphor states that one thing is another.",
                    "Short sentences can create tension, pace or shock; long sentences can create flow or detail.",
                    "Tone is the writer's attitude; mood is the atmosphere felt by the reader.",
                    "Alliteration, sibilance and onomatopoeia all affect sound and emphasis.",
                ],
                [
                    (
                        "Analyse: 'The queue crawled forward, an endless serpent of coats and umbrellas.' [3]",
                        [
                            "Quote 'endless serpent' and identify the metaphor comparing the queue to a serpent.",
                            "Explain connotations: 'serpent' suggests something long, slow, twisting and perhaps threatening.",
                            "State the effect: the reader feels the queue is frustratingly long and moving painfully slowly.",
                        ],
                        "The metaphor 'endless serpent' makes the queue seem long, slow and unpleasant, so the reader shares the waiters' frustration.",
                    ),
                    (
                        "How does the writer create tension in: 'The door opened. Nothing. Then footsteps.'? [2]",
                        [
                            "Identify the structure: three very short sentences create a pause-and-punch rhythm.",
                            "Explain the effect: the fragments slow the pace, then reveal a sound, building suspense and uncertainty.",
                        ],
                        "Short fragmented sentences create suspense by pausing the action and revealing the footsteps one beat at a time.",
                    ),
                ],
                [
                    "Always explain the effect on the reader or meaning, not just the technique name.",
                    "Choose two or three strong examples rather than listing many weak ones.",
                    "Use tentative language such as 'suggests', 'implies' or 'could make the reader feel' when the effect is open to interpretation.",
                ],
                [
                    "Writing 'the writer uses a metaphor' and stopping without explaining the effect.",
                    "Calling every comparison a simile, even when 'like' or 'as' is missing.",
                    "Ignoring sentence structure and focusing only on individual words.",
                ],
                [
                    ("What should follow the name of a technique?", "The effect it creates on the reader or meaning."),
                    ("Metaphor versus simile?", "A simile compares using 'like' or 'as'; a metaphor states one thing is another."),
                    ("What effect can short sentences create?", "Tension, urgency, shock or a quick pace."),
                    ("What is connotation?", "The feelings or ideas a word suggests beyond its literal meaning."),
                ],
                [
                    (
                        "'The city slept under a blanket of fog.' What technique is used?",
                        ["Simile", "Metaphor", "Onomatopoeia", "Repetition"],
                        "B",
                        "Metaphor",
                        "The fog is called a 'blanket' directly, without 'like' or 'as'.",
                    ),
                    (
                        "Why might a writer repeat the word 'never' at the start of three sentences?",
                        ["To make the sentences longer", "To create a strong, insistent tone", "To add factual detail", "To change the tense"],
                        "B",
                        "To create a strong, insistent tone",
                        "Repetition of 'never' stresses the idea and gives the writing an emphatic rhythm.",
                    ),
                    (
                        "Which response explains writer's effect best?",
                        [
                            "'It uses adjectives.'",
                            "'The verb 'screeched' makes the brakes sound sudden and harsh, creating tension.'",
                            "'There are lots of words in the sentence.'",
                            "'The writer uses imagery.'",
                        ],
                        "B",
                        "'The verb 'screeched' makes the brakes sound sudden and harsh, creating tension.'",
                        "It quotes a precise word and explains its effect, instead of only labelling a technique.",
                    ),
                ],
            ),
            _topic(
                "summary-writing",
                "Summary writing",
                "Select relevant points, combine related ideas, paraphrase accurately and write concisely for the task.",
                [
                    ("Finding the points", [
                        "Read the question first to know which part of the passage matters.",
                        "Underline or list each relevant point, ignoring examples, repetition and irrelevant detail.",
                        "Check every point against the question: does it answer the task exactly?",
                    ]),
                    ("Writing the summary", [
                        "Paraphrase in your own words while keeping the original meaning.",
                        "Combine closely related points into one clear sentence.",
                        "Use linking words to keep the summary smooth and concise.",
                        "Do not add your own opinion or extra information.",
                    ]),
                ],
                [
                    "A summary rewards relevant content, not personal judgements.",
                    "Paraphrase means rewriting the meaning in your own words.",
                    "Leave out repeated ideas, illustrative examples and background storytelling.",
                    "Write in continuous prose unless the question asks for a list.",
                    "Keep within the word limit; extra words can cost marks and add irrelevant content.",
                ],
                [
                    (
                        "Read: 'Students sleep less because they use phones late at night. They also drink coffee to stay awake, which makes it harder to fall asleep.' Summarise the causes of students' tiredness in 15 words.",
                        [
                            "Identify the relevant points: late-night phone use and coffee to stay awake.",
                            "Paraphrase: using phones at night and drinking coffee, which delays sleep.",
                            "Combine concisely: tiredness is caused by late-night phone use and coffee that delays sleep.",
                        ],
                        "Tiredness is caused by late-night phone use and coffee that delays sleep.",
                    ),
                    (
                        "A text says: 'Gardens teach responsibility. For example, Sam waters the beans every morning.' Which detail belongs in a summary of the benefits of school gardens?",
                        [
                            "Identify the main benefit: gardens teach responsibility.",
                            "Recognise that 'Sam waters the beans' is a specific example supporting the point.",
                            "Keep the general benefit and leave out the illustrative example.",
                        ],
                        "Gardens teach responsibility; leave out the example about Sam.",
                    ),
                ],
                [
                    "Number the points you find so you can check that you have included them all.",
                    "Spend one or two minutes planning before you write the summary.",
                    "Keep the same meaning as the passage rather than changing it to your own opinion.",
                ],
                [
                    "Copying full sentences from the text without paraphrasing.",
                    "Including every example and repetition, which wastes words.",
                    "Adding new facts or opinions that are not in the passage.",
                ],
                [
                    ("What is a summary assessed on?", "Relevant key points written concisely in your own words."),
                    ("What does paraphrase mean?", "Rewrite the meaning in different words without changing it."),
                    ("What should you do with examples and repetition?", "Leave them out; include the main points only."),
                    ("Should you add your opinion in a summary?", "No. Include only information from the passage."),
                ],
                [
                    (
                        "Which sentence is the best paraphrase of: 'The museum charges no entry fee, so families can visit cheaply.'?",
                        [
                            "The museum charges no entry fee, so families can visit cheaply.",
                            "Free entry allows families to visit at low cost.",
                            "Families love visiting museums because they are fun.",
                            "The museum is expensive but popular with families.",
                        ],
                        "B",
                        "Free entry allows families to visit at low cost.",
                        "It keeps the original meaning in different words without adding opinion.",
                    ),
                    (
                        "What should a summary of a passage about 'problems caused by traffic' include?",
                        [
                            "Every car colour mentioned",
                            "Only relevant problems, such as pollution and delays",
                            "The writer's childhood memories",
                            "Your own solution to traffic",
                        ],
                        "B",
                        "Only relevant problems, such as pollution and delays",
                        "A summary must answer the task and include only relevant points from the text.",
                    ),
                    (
                        "Why should you keep within the word limit?",
                        [
                            "Longer summaries always score more",
                            "Extra wording can add irrelevant content or be penalised",
                            "It is only a suggestion",
                            "It makes the text more formal",
                        ],
                        "B",
                        "Extra wording can add irrelevant content or be penalised",
                        "Concise summaries focus on key points and follow the task instructions.",
                    ),
                ],
            ),
            _topic(
                "directed-writing",
                "Directed writing",
                "Adapt form, register, tone and content to a specified audience and purpose, using evidence from the source material.",
                [
                    ("Unpacking the task", [
                        "Identify the form: letter, speech, article, report, diary entry or interview.",
                        "Identify the audience and purpose: persuade, advise, explain, argue or entertain.",
                        "Select details from the passage that fit the purpose and audience.",
                    ]),
                    ("Shaping the response", [
                        "Use a clear opening that addresses the audience appropriately.",
                        "Develop each point with detail, example or explanation from the source.",
                        "Match register: formal for a letter to an official, lively but controlled for a speech.",
                        "Close with an ending suited to the chosen form.",
                    ]),
                ],
                [
                    "Register is the level of formality that fits the audience and purpose.",
                    "Letters have a salutation and sign-off; speeches address the audience; articles often have a headline.",
                    "Purpose controls tone: persuade means convince, advise means help, argue means build a reasoned case.",
                    "In directed writing, develop source evidence rather than inventing unrelated facts.",
                    "A strong opening signals form, audience and purpose.",
                ],
                [
                    (
                        "Write the opening of a speech to a school council persuading them to improve recycling. The passage says students throw away recyclable paper and plastic and bins are too few. [3]",
                        [
                            "Signal form and audience: greet the council members directly.",
                            "State the purpose clearly: urge action on recycling.",
                            "Use source evidence: mention paper and plastic waste and too few bins.",
                        ],
                        "'Good morning, members of the school council. I am here to ask you to improve recycling at our school. Every day students throw away paper and plastic that could be recycled, and our few bins make it too easy to put it in the general waste.'",
                    ),
                    (
                        "Which feature best fits an article for a school magazine?",
                        [
                            "Identify the form: an article for a school magazine.",
                            "Consider the audience and tone: students expect a lively style.",
                            "Choose the matching feature: a catchy headline and short paragraphs.",
                        ],
                        "A catchy headline, short paragraphs and a lively tone",
                    ),
                ],
                [
                    "Open with a sentence that makes the form and audience clear.",
                    "Use source details as evidence and explain why each detail matters.",
                    "Use rhetorical questions or direct address for speeches and articles when they suit the audience.",
                ],
                [
                    "Writing a story with no clear audience or form.",
                    "Using the wrong tone, such as slang in an official letter.",
                    "Copying source text without developing it for the purpose.",
                ],
                [
                    ("What three things should you identify first in directed writing?", "Form, audience and purpose."),
                    ("What is register?", "The level of formality that fits the audience and purpose."),
                    ("How should you use source material?", "Select relevant evidence and develop it to support your purpose."),
                    ("What opening should a speech have?", "A greeting that addresses the audience and states the reason for speaking."),
                ],
                [
                    (
                        "You must write a formal letter to a council official about a new bus route. Which opening is best?",
                        [
                            "'Hey, so about the bus...'",
                            "'Dear Councillor, I am writing to raise concerns about the new bus route.'",
                            "'Once upon a time there was a bus.'",
                            "'Bus routes are boring sometimes.'",
                        ],
                        "B",
                        "'Dear Councillor, I am writing to raise concerns about the new bus route.'",
                        "It uses a formal salutation and states the purpose clearly for an official reader.",
                    ),
                    (
                        "In a persuasive speech, which sentence uses source evidence appropriately?",
                        [
                            "'I think recycling is nice.'",
                            "'The passage says 60% of school waste is paper, so adding paper bins would cut landfill waste sharply.'",
                            "'Some people recycle, some do not.'",
                            "'We should recycle because my friend says so.'",
                        ],
                        "B",
                        "'The passage says 60% of school waste is paper, so adding paper bins would cut landfill waste sharply.'",
                        "It uses a specific source detail and develops it into an argument for the audience.",
                    ),
                    (
                        "Which form usually starts with a headline and uses a lively tone for a wide audience?",
                        ["Diary entry", "Article", "Formal report", "Letter"],
                        "B",
                        "Article",
                        "Articles are written for readers and often use a headline and engaging style.",
                    ),
                ],
            ),
            _topic(
                "descriptive-narrative-writing",
                "Descriptive and narrative writing",
                "Plan coherent writing with controlled structure, precise vocabulary, varied sentences and deliberate detail.",
                [
                    ("Planning a narrative", [
                        "Choose a clear situation, conflict and turning point before you start writing.",
                        "Use a strong opening that drops the reader into action, voice or a striking image.",
                        "Plan an ending that resolves or changes something so the story feels complete.",
                    ]),
                    ("Making writing vivid", [
                        "Show rather than tell: use action, dialogue and sensory detail to reveal feelings.",
                        "Vary sentence length to control pace and emphasis.",
                        "Use precise verbs and specific nouns instead of vague adjectives.",
                        "Keep tense, viewpoint and paragraphing consistent.",
                    ]),
                ],
                [
                    "Narrative writing tells a story with a sequence of events; descriptive writing creates a vivid impression.",
                    "Show, don't tell: reveal feelings through actions, thoughts and the senses.",
                    "Paragraphs can signal changes in time, place, focus or speaker.",
                    "Dialogue should be punctuated correctly and should move the story or reveal character.",
                    "A strong opening and a purposeful ending are often rewarded by examiners.",
                ],
                [
                    (
                        "Improve: 'I was scared when I walked into the old house.' Show the fear in two sentences.",
                        [
                            "Replace the telling word 'scared' with physical reactions and sensory detail.",
                            "Add precise verbs and a specific image.",
                            "Keep it concise while implying fear.",
                        ],
                        "'My hand shook on the cold door handle. Somewhere above me, the floorboards creaked under a weight I could not see.'",
                    ),
                    (
                        "Which sentence is the best opening for a story about a storm?",
                        [
                            "Compare the options: an opening should hook the reader quickly.",
                            "Look for action or a striking image rather than background explanation.",
                            "Choose the sentence with immediate drama and imagery: the lightning line.",
                        ],
                        "'Lightning split the sky, and the lights in every window went out at once.'",
                    ),
                ],
                [
                    "Spend five minutes planning characters, setting, problem and ending.",
                    "Use a hook in the first line rather than background explanation.",
                    "Return to an image or object from the opening to make the ending feel complete.",
                ],
                [
                    "Writing description with no event or change.",
                    "Using dialogue that does not reveal character or advance the story.",
                    "Switching tense or viewpoint partway through.",
                ],
                [
                    ("What does 'show, don't tell' mean?", "Reveal feelings and ideas through actions, senses, thoughts and images instead of naming them directly."),
                    ("What should a strong narrative opening do?", "Hook the reader immediately with action, image, voice or tension."),
                    ("Why vary sentence length?", "To control pace and emphasis."),
                    ("Why does a narrative ending need purpose?", "It should resolve or change something so the story feels complete."),
                ],
                [
                    (
                        "Which sentence uses the best 'show, don't tell' technique?",
                        [
                            "'She was nervous.'",
                            "'Her fingers tapped the desk and she checked the clock every few seconds.'",
                            "'The nervous girl was in the room.'",
                            "'Nervousness was felt by her.'",
                        ],
                        "B",
                        "'Her fingers tapped the desk and she checked the clock every few seconds.'",
                        "It reveals nervousness through actions instead of naming the feeling.",
                    ),
                    (
                        "Which pair is most important to plan before writing a narrative?",
                        ["Title and font", "Conflict and turning point", "Page count and margins", "Number of adjectives"],
                        "B",
                        "Conflict and turning point",
                        "A story needs a problem and a moment of change to hold the reader's attention.",
                    ),
                    (
                        "Which sentence creates the most tension?",
                        [
                            "'I walked to the door.'",
                            "'The floor creaked behind me, and the key would not turn.'",
                            "'The house was old and large.'",
                            "'I went inside and looked around.'",
                        ],
                        "B",
                        "'The floor creaked behind me, and the key would not turn.'",
                        "The sound and the stuck key create danger and uncertainty.",
                    ),
                ],
            ),
        ],
    ),
    _subject(
        "biology-0610",
        "Biology (0610)",
        "0610",
        "Cambridge IGCSE Biology (0610): cells and organisation, transport, molecules and enzymes, plant and human nutrition, respiration, gas exchange, inheritance and evolution.",
        [
            _topic(
                "cell-structure-organisation",
                "Cell structure and organisation",
                "Compare animal, plant and specialised cells; explain functions of cell structures, levels of organisation and microscopy.",
                [
                    ("Cells and their structures", [
                        "Animal cells have a nucleus, cytoplasm, cell membrane, mitochondria and ribosomes.",
                        "Plant cells also have a cell wall, a large permanent vacuole and chloroplasts.",
                        "The nucleus controls cell activities and contains DNA; mitochondria release energy by aerobic respiration; ribosomes make proteins.",
                    ]),
                    ("Specialised cells and organisation", [
                        "Specialised cells are adapted for one job, such as root hair cells absorbing water and red blood cells carrying oxygen.",
                        "Organisation order: cell, tissue, organ, organ system, organism.",
                        "Microscopes magnify images; magnification equals image size divided by actual size.",
                    ]),
                ],
                [
                    "Magnification = image size ÷ actual size.",
                    "Total magnification = eyepiece lens magnification × objective lens magnification.",
                    "The plant cell wall is made of cellulose and gives support.",
                    "Chloroplasts absorb light for photosynthesis; the vacuole stores cell sap.",
                    "Multicellular organisms have levels of organisation from cells to organ systems.",
                ],
                [
                    (
                        "A cell is 0.02 mm wide. Its image is 4 mm wide. Calculate the magnification.",
                        [
                            "Use magnification = image size ÷ actual size.",
                            "Substitute the values: 4 ÷ 0.02 = 200.",
                            "Magnification has no units.",
                        ],
                        "×200",
                    ),
                    (
                        "Explain one adaptation of a root hair cell for absorbing water.",
                        [
                            "Root hair cells have a long extension that increases surface area.",
                            "More surface area increases the rate of water uptake by osmosis.",
                            "They have no chloroplasts because they are underground and do not photosynthesise.",
                        ],
                        "The long hair-like extension increases surface area for faster water absorption.",
                    ),
                ],
                [
                    "Use 'increases surface area for...' when explaining adaptations.",
                    "Convert actual size and image size to the same unit before dividing.",
                    "Do not say animal cells have a cell wall; only plant cells do.",
                ],
                [
                    "Confusing chloroplasts with mitochondria.",
                    "Giving magnification a unit such as mm or cm.",
                    "Listing organelles without linking structure to function.",
                ],
                [
                    ("Function of mitochondria?", "Site of aerobic respiration, releasing energy for the cell."),
                    ("Three structures found in plant cells only?", "Cell wall, chloroplasts and a large permanent vacuole."),
                    ("What is a tissue?", "A group of similar cells working together for a particular function."),
                    ("How do you calculate magnification?", "Image size ÷ actual size."),
                ],
                [
                    (
                        "Which structure controls the activities of a cell?",
                        ["Cell membrane", "Nucleus", "Cytoplasm", "Cell wall"],
                        "B",
                        "Nucleus",
                        "The nucleus contains DNA and controls the cell's activities.",
                    ),
                    (
                        "A root hair cell has a long extension. How does this help?",
                        ["It makes food by photosynthesis", "It increases surface area for absorbing water", "It helps the cell divide faster", "It stores starch"],
                        "B",
                        "It increases surface area for absorbing water",
                        "A larger surface area increases the rate of water uptake by osmosis.",
                    ),
                    (
                        "Which order is correct?",
                        [
                            "Organ → tissue → cell → organ system",
                            "Cell → tissue → organ → organ system",
                            "Tissue → cell → organ system → organ",
                            "Cell → organ → tissue → organ system",
                        ],
                        "B",
                        "Cell → tissue → organ → organ system",
                        "Cells form tissues, tissues form organs, and organs work together as organ systems.",
                    ),
                ],
            ),
            _topic(
                "movement-substances",
                "Movement of substances",
                "Explain diffusion, osmosis and active transport, including factors that affect movement across cell membranes.",
                [
                    ("Diffusion and osmosis", [
                        "Diffusion is the net movement of particles from high to low concentration down a concentration gradient.",
                        "Osmosis is the net movement of water through a partially permeable membrane from high to low water potential.",
                        "Active transport moves particles against a concentration gradient using energy from respiration.",
                    ]),
                    ("Applying the processes", [
                        "Diffusion explains gas exchange in alveoli and leaves, and food colouring spreading through water.",
                        "Osmosis explains water uptake by root hairs and turgor in plant cells.",
                        "Active transport explains mineral uptake by roots and glucose absorption in the small intestine.",
                    ]),
                ],
                [
                    "The rate of diffusion increases with a larger concentration gradient, higher temperature, larger surface area and shorter distance.",
                    "Osmosis moves only water molecules through a partially permeable membrane.",
                    "Active transport requires carrier proteins and energy from respiration.",
                    "Plant cells become turgid in dilute solution and plasmolysed in concentrated solution.",
                    "Animal cells may burst in pure water and shrink in concentrated salt solution.",
                ],
                [
                    (
                        "State two ways to increase the rate of diffusion of oxygen into a cell.",
                        [
                            "Recall the factors that affect diffusion rate.",
                            "Choose surface area and concentration gradient.",
                            "State the direction: a larger surface area or steeper concentration gradient increases the rate.",
                        ],
                        "A larger surface area and a steeper concentration gradient.",
                    ),
                    (
                        "A plant cell is placed in concentrated salt solution. Explain what happens.",
                        [
                            "The water potential outside the cell is lower than inside the cell.",
                            "Water leaves the cell by osmosis through the partially permeable membrane.",
                            "The vacuole shrinks and the cell becomes plasmolysed.",
                        ],
                        "Water leaves by osmosis, so the cell loses turgor and becomes plasmolysed.",
                    ),
                ],
                [
                    "Always describe the membrane as 'partially permeable' in osmosis answers.",
                    "Include 'net movement' and 'concentration gradient' in diffusion definitions.",
                    "If a question says 'against the gradient', the answer is active transport.",
                ],
                [
                    "Saying particles move from low to high concentration in diffusion.",
                    "Forgetting that osmosis is a type of diffusion involving water only.",
                    "Saying active transport does not need energy.",
                ],
                [
                    ("Definition of diffusion?", "Net movement of particles from an area of higher concentration to lower concentration."),
                    ("Definition of osmosis?", "Net movement of water through a partially permeable membrane from higher to lower water potential."),
                    ("When is active transport used in roots?", "To absorb mineral ions from the soil against their concentration gradient."),
                    ("What happens to a plant cell in concentrated salt solution?", "It loses water by osmosis and becomes plasmolysed."),
                ],
                [
                    (
                        "Which process moves water into a root hair cell?",
                        ["Diffusion of sugar", "Osmosis", "Active transport of water", "Evaporation"],
                        "B",
                        "Osmosis",
                        "Water moves into the root hair cell by osmosis through the partially permeable membrane.",
                    ),
                    (
                        "Which process requires energy from respiration?",
                        ["Diffusion", "Osmosis", "Active transport", "Evaporation"],
                        "C",
                        "Active transport",
                        "Active transport uses carrier proteins and energy to move substances against a concentration gradient.",
                    ),
                    (
                        "A student puts a potato piece in pure water. What happens to its mass and why?",
                        [
                            "It loses mass because water leaves by osmosis",
                            "It gains mass because water enters by osmosis",
                            "It loses mass because salt enters",
                            "Its mass stays the same",
                        ],
                        "B",
                        "It gains mass because water enters by osmosis",
                        "The potato cells have lower water potential than pure water, so water enters by osmosis.",
                    ),
                ],
            ),
            _topic(
                "biological-molecules-enzymes",
                "Biological molecules and enzymes",
                "Describe carbohydrates, proteins and lipids, and explain enzyme action, specificity and effects of temperature and pH.",
                [
                    ("Biological molecules", [
                        "Carbohydrates contain carbon, hydrogen and oxygen; examples include starch, glycogen and glucose.",
                        "Proteins are made of amino acids and contain nitrogen; they are used for growth and repair.",
                        "Lipids are made of glycerol and fatty acids and store energy.",
                    ]),
                    ("Enzymes", [
                        "Enzymes are biological catalysts that speed up reactions without being used up.",
                        "Each enzyme has an active site that is specific to its substrate, often described as a lock and key.",
                        "Enzyme activity increases with temperature up to the optimum, then denatures; pH also affects activity.",
                    ]),
                ],
                [
                    "Food tests: iodine for starch (blue-black), Benedict's for reducing sugars (brick-red on heating), Biuret for protein (purple), ethanol emulsion for lipids (cloudy white).",
                    "Enzymes are proteins.",
                    "The optimum temperature for human enzymes is about 37 °C.",
                    "Denaturation changes the shape of the active site so the substrate no longer fits.",
                    "Amylase breaks starch into maltose; lipase breaks lipids into fatty acids and glycerol.",
                ],
                [
                    (
                        "Describe what happens to an enzyme when heated well above its optimum temperature.",
                        [
                            "High temperature breaks bonds that hold the enzyme in shape.",
                            "The shape of the active site changes, which is called denaturation.",
                            "The substrate can no longer fit, so the reaction rate falls.",
                        ],
                        "The enzyme denatures: its active site changes shape, so the substrate no longer fits.",
                    ),
                    (
                        "A student tests a food sample with iodine and gets a blue-black colour. What does this show?",
                        [
                            "Recall the iodine test for starch.",
                            "Blue-black is a positive result.",
                            "State the conclusion: the food contains starch.",
                        ],
                        "The food contains starch.",
                    ),
                ],
                [
                    "Use 'denature' and 'active site shape' in temperature and pH answers.",
                    "For food tests, state the reagent, the result and the conclusion.",
                    "Remember that enzymes are not used up and can be reused.",
                ],
                [
                    "Saying enzymes are killed by high temperature; they are denatured.",
                    "Mixing up the colour results for iodine and Benedict's tests.",
                    "Forgetting that enzymes are proteins.",
                ],
                [
                    ("What is an enzyme?", "A biological catalyst made of protein that speeds up reactions."),
                    ("What happens when an enzyme denatures?", "Its active site changes shape and the substrate no longer fits."),
                    ("Iodine test result for starch?", "Blue-black."),
                    ("What are proteins made of?", "Amino acids."),
                ],
                [
                    (
                        "Which test detects protein?",
                        ["Iodine test", "Benedict's test", "Biuret test", "Ethanol emulsion test"],
                        "C",
                        "Biuret test",
                        "Biuret reagent turns purple in the presence of protein.",
                    ),
                    (
                        "Why does enzyme activity fall above the optimum temperature?",
                        ["The enzyme is used up", "The active site denatures", "Substrate concentration increases", "The pH becomes neutral"],
                        "B",
                        "The active site denatures",
                        "High temperature changes the active site shape so the substrate cannot fit.",
                    ),
                    (
                        "Lipase breaks down lipids into:",
                        ["Glucose and oxygen", "Fatty acids and glycerol", "Amino acids", "Maltose"],
                        "B",
                        "Fatty acids and glycerol",
                        "Lipase digests lipids into fatty acids and glycerol.",
                    ),
                ],
            ),
            _topic(
                "plant-nutrition-transport",
                "Plant nutrition and transport",
                "Explain photosynthesis, limiting factors, mineral requirements and transport through xylem and phloem.",
                [
                    ("Photosynthesis", [
                        "Photosynthesis uses light energy, carbon dioxide and water to make glucose and oxygen in chloroplasts.",
                        "Chlorophyll absorbs light energy.",
                        "Limiting factors include light intensity, carbon dioxide concentration and temperature.",
                    ]),
                    ("Transport and minerals", [
                        "Root hairs absorb water by osmosis and mineral ions by active transport.",
                        "Xylem transports water and minerals upward in one direction from roots to leaves.",
                        "Phloem transports dissolved sugars up and down from leaves to the rest of the plant; transpiration pulls water up the xylem.",
                    ]),
                ],
                [
                    "Word equation: carbon dioxide + water → glucose + oxygen, using light energy and chlorophyll.",
                    "Nitrate ions are needed for protein synthesis and growth; magnesium ions are needed for chlorophyll.",
                    "Transpiration is the loss of water vapour from leaves through stomata.",
                    "Xylem vessels are dead hollow tubes; phloem cells are living.",
                    "Transpiration rate increases with high light intensity, high temperature, wind and low humidity.",
                ],
                [
                    (
                        "Explain how a plant uses light energy in photosynthesis.",
                        [
                            "Light energy is absorbed by chlorophyll in chloroplasts.",
                            "The energy converts carbon dioxide and water into glucose and oxygen.",
                            "The energy is stored in the chemical bonds of glucose.",
                        ],
                        "Chlorophyll absorbs light energy and uses it to convert carbon dioxide and water into glucose and oxygen.",
                    ),
                    (
                        "A plant has yellow leaves. Suggest a mineral deficiency.",
                        [
                            "Yellow leaves indicate a lack of chlorophyll.",
                            "Magnesium is needed to make chlorophyll.",
                            "Therefore the plant may lack magnesium ions.",
                        ],
                        "Magnesium deficiency.",
                    ),
                ],
                [
                    "Learn the balanced equation: 6CO2 + 6H2O → C6H12O6 + 6O2.",
                    "Remember that xylem transports upward and phloem transports both ways.",
                    "For limiting factor graphs, describe the plateau and explain which factor limits the rate next.",
                ],
                [
                    "Saying plants respire only at night; they respire all the time.",
                    "Confusing xylem and phloem functions.",
                    "Forgetting that mineral ions are taken up by active transport.",
                ],
                [
                    ("Word equation for photosynthesis?", "Carbon dioxide + water → glucose + oxygen, using light energy and chlorophyll."),
                    ("What does xylem transport?", "Water and mineral ions upward from the roots."),
                    ("What does phloem transport?", "Dissolved sugars up and down the plant."),
                    ("Why is magnesium needed?", "To make chlorophyll for photosynthesis."),
                ],
                [
                    (
                        "Which factor is not a limiting factor for photosynthesis?",
                        ["Light intensity", "Carbon dioxide concentration", "Oxygen concentration", "Temperature"],
                        "C",
                        "Oxygen concentration",
                        "Oxygen is a product of photosynthesis, not a raw material that limits the rate.",
                    ),
                    (
                        "Water and minerals travel to leaves in:",
                        ["Phloem", "Xylem", "Stomata", "Root hair cells"],
                        "B",
                        "Xylem",
                        "Xylem vessels transport water and mineral ions upward from the roots.",
                    ),
                    (
                        "A plant is grown in a solution lacking nitrate ions. What is the likely effect?",
                        ["Yellow leaves from lack of chlorophyll", "Poor growth from lack of protein synthesis", "Wilting from lack of water", "Increased flowering"],
                        "B",
                        "Poor growth from lack of protein synthesis",
                        "Nitrate ions are needed to make amino acids and proteins for growth.",
                    ),
                ],
            ),
            _topic(
                "human-nutrition-digestion",
                "Human nutrition and digestion",
                "Describe a balanced diet, digestive organs, enzyme roles and absorption in the small intestine.",
                [
                    ("Balanced diet and digestive system", [
                        "A balanced diet contains carbohydrates, proteins, lipids, vitamins, minerals, water and fibre in the right amounts.",
                        "The alimentary canal includes the mouth, oesophagus, stomach, small intestine, large intestine, rectum and anus; the liver and pancreas add secretions.",
                        "Physical digestion breaks food into smaller pieces; chemical digestion uses enzymes.",
                    ]),
                    ("Enzymes and absorption", [
                        "Amylase digests starch to maltose; protease digests proteins to amino acids; lipase digests lipids to fatty acids and glycerol.",
                        "Bile from the liver emulsifies fats and neutralises stomach acid.",
                        "Villi in the small intestine increase surface area for absorption; they have thin walls and a rich blood supply.",
                    ]),
                ],
                [
                    "Carbohydrases such as amylase work best at around pH 7; pepsin works in the acidic stomach at about pH 2.",
                    "Bile is stored in the gall bladder and is not an enzyme.",
                    "Villi increase surface area and their thin walls shorten the diffusion distance.",
                    "Fibre prevents constipation; water keeps cells hydrated.",
                    "Egestion removes undigested food; excretion removes metabolic waste such as carbon dioxide.",
                ],
                [
                    (
                        "Explain one way the small intestine is adapted for absorption.",
                        [
                            "Name a feature: villi.",
                            "Explain the effect: villi increase the surface area for absorption of digested food.",
                            "Link to the benefit: more nutrients diffuse into the blood quickly.",
                        ],
                        "Villi increase the surface area for absorption, so digested nutrients diffuse into the blood faster.",
                    ),
                    (
                        "Why does stomach protease work well in the stomach but not in the small intestine?",
                        [
                            "Stomach protease works best in acidic pH.",
                            "The stomach contains hydrochloric acid, giving a low pH.",
                            "The small intestine has bile and pancreatic juice, making it alkaline, so the enzyme is less active.",
                        ],
                        "It is adapted to acidic pH in the stomach; alkaline conditions in the small intestine reduce its activity.",
                    ),
                ],
                [
                    "Name the substrate, enzyme and products for each digestive enzyme.",
                    "Never call bile an enzyme.",
                    "For absorption questions, link structure such as villi, thin walls and capillaries to function.",
                ],
                [
                    "Saying bile digests fat; bile only emulsifies it.",
                    "Confusing egestion with excretion.",
                    "Mixing up the products of protease (amino acids) and lipase (fatty acids and glycerol).",
                ],
                [
                    ("What does amylase break starch into?", "Maltose."),
                    ("What does bile do?", "Emulsifies fats and neutralises stomach acid."),
                    ("How are villi adapted for absorption?", "Large surface area, thin walls and a rich blood supply."),
                    ("What is the difference between egestion and excretion?", "Egestion removes undigested food; excretion removes metabolic waste."),
                ],
                [
                    (
                        "Which enzyme digests proteins?",
                        ["Amylase", "Protease", "Lipase", "Bile"],
                        "B",
                        "Protease",
                        "Protease breaks proteins down into amino acids.",
                    ),
                    (
                        "Which is the main role of bile?",
                        ["Digest starch into maltose", "Emulsify fats and neutralise stomach acid", "Absorb water in the colon", "Make protein from amino acids"],
                        "B",
                        "Emulsify fats and neutralise stomach acid",
                        "Bile breaks large fat droplets into smaller ones and neutralises acidic chyme.",
                    ),
                    (
                        "Why do villi have thin walls?",
                        ["To make food taste better", "To shorten the distance for diffusion into the blood", "To produce enzymes", "To store water"],
                        "B",
                        "To shorten the distance for diffusion into the blood",
                        "Thin walls let digested nutrients reach the capillaries quickly.",
                    ),
                ],
            ),
            _topic(
                "respiration-gas-exchange",
                "Respiration and gas exchange",
                "Compare aerobic and anaerobic respiration and explain gas exchange and the role of the circulatory system.",
                [
                    ("Respiration", [
                        "Aerobic respiration uses oxygen to release energy from glucose: glucose + oxygen → carbon dioxide + water.",
                        "Anaerobic respiration releases less energy without oxygen; in muscles glucose → lactic acid, and in yeast glucose → ethanol + carbon dioxide.",
                        "Respiration releases energy for muscle contraction, growth, active transport and maintaining body temperature.",
                    ]),
                    ("Gas exchange and circulation", [
                        "Alveoli are adapted for gas exchange: large surface area, thin walls, moist lining and rich blood supply.",
                        "Breathing moves air in and out; ventilation brings oxygen in and removes carbon dioxide.",
                        "Blood transports oxygen in red blood cells using haemoglobin and carries carbon dioxide to the lungs; the heart pumps blood around the body.",
                    ]),
                ],
                [
                    "Aerobic word equation: glucose + oxygen → carbon dioxide + water (+ energy).",
                    "Anaerobic respiration in muscle: glucose → lactic acid; in yeast: glucose → ethanol + carbon dioxide.",
                    "Alveoli have a large surface area, thin walls, moisture and a good blood supply.",
                    "Oxygen is carried by haemoglobin in red blood cells.",
                    "Exercise increases breathing rate, heart rate and depth of breathing.",
                ],
                [
                    (
                        "Explain why breathing rate increases during exercise.",
                        [
                            "Muscles need more energy from aerobic respiration.",
                            "They need more oxygen and must remove more carbon dioxide.",
                            "Breathing rate and depth increase to meet this demand.",
                        ],
                        "Exercising muscles need more oxygen and produce more carbon dioxide, so breathing rate and depth increase.",
                    ),
                    (
                        "Compare the energy yield of aerobic and anaerobic respiration.",
                        [
                            "Aerobic respiration uses oxygen and releases more energy per glucose molecule.",
                            "Anaerobic respiration occurs without oxygen and releases less energy.",
                            "Anaerobic respiration produces lactic acid in muscles, which leads to oxygen debt.",
                        ],
                        "Aerobic respiration releases more energy per glucose than anaerobic respiration.",
                    ),
                ],
                [
                    "Learn both anaerobic equations: muscles produce lactic acid; yeast produces ethanol and carbon dioxide.",
                    "Link alveoli adaptations directly to faster gas diffusion.",
                    "Use 'oxygen debt' to explain why breathing stays fast after exercise.",
                ],
                [
                    "Saying plants do not respire.",
                    "Confusing breathing, which is ventilation, with respiration, which releases energy.",
                    "Writing that anaerobic respiration in muscles produces carbon dioxide; it produces lactic acid.",
                ],
                [
                    ("Aerobic respiration word equation?", "Glucose + oxygen → carbon dioxide + water (+ energy)."),
                    ("Anaerobic respiration in muscles produces?", "Lactic acid."),
                    ("Anaerobic respiration in yeast produces?", "Ethanol and carbon dioxide."),
                    ("Two adaptations of alveoli?", "Thin walls and a large surface area, plus a rich blood supply and moisture."),
                ],
                [
                    (
                        "Which product of anaerobic respiration in yeast makes bread rise?",
                        ["Lactic acid", "Carbon dioxide", "Oxygen", "Ethanol"],
                        "B",
                        "Carbon dioxide",
                        "Bubbles of carbon dioxide gas become trapped in dough and make it rise.",
                    ),
                    (
                        "Why do alveoli have a rich blood supply?",
                        ["To carry oxygen away quickly and maintain a steep concentration gradient", "To make the lungs heavier", "To store air", "To produce mucus"],
                        "A",
                        "To carry oxygen away quickly and maintain a steep concentration gradient",
                        "Blood removes oxygen and brings carbon dioxide, keeping diffusion gradients steep.",
                    ),
                    (
                        "Which statement is correct?",
                        ["Respiration only happens in the lungs", "Anaerobic respiration releases more energy than aerobic", "Respiration releases energy from glucose", "Breathing is a chemical reaction"],
                        "C",
                        "Respiration releases energy from glucose",
                        "Respiration is the chemical breakdown of glucose to release energy in cells.",
                    ),
                ],
            ),
            _topic(
                "inheritance-evolution",
                "Inheritance and evolution",
                "Explain DNA, genes, chromosomes, inheritance patterns, variation, natural selection and selective breeding.",
                [
                    ("DNA, genes and inheritance", [
                        "DNA is a double helix that carries genetic information; genes are sections of DNA that code for proteins.",
                        "Chromosomes are found in the nucleus; humans have 23 pairs and gametes have one chromosome from each pair.",
                        "Alleles are different versions of a gene; a dominant allele shows in the phenotype when present, while a recessive allele needs two copies.",
                    ]),
                    ("Variation, selection and breeding", [
                        "Variation can be genetic through inherited alleles and mutation, or environmental through diet, exercise and climate.",
                        "Natural selection: organisms with advantageous inherited variations survive and reproduce, passing their alleles to offspring.",
                        "Selective breeding chooses parents with desired traits; it can reduce genetic variation and cause health problems.",
                        "A Punnett square predicts the genotype and phenotype ratios of offspring.",
                    ]),
                ],
                [
                    "Human body cells have 46 chromosomes (23 pairs); gametes have 23.",
                    "Genotype is the alleles present; phenotype is the observable characteristic.",
                    "A cross between two heterozygous parents (Bb × Bb) gives a 3:1 dominant to recessive phenotype ratio.",
                    "A mutation is a random change in DNA that can create new alleles.",
                    "Antibiotic resistance in bacteria is evidence of natural selection.",
                ],
                [
                    (
                        "In pea plants, tall (T) is dominant to short (t). Cross two heterozygous tall plants (Tt × Tt). Give the phenotype ratio.",
                        [
                            "Write the gametes each parent can produce: T and t.",
                            "Complete the Punnett square: TT, Tt, Tt, tt.",
                            "Count phenotypes: three tall and one short, giving 3:1.",
                        ],
                        "3 tall : 1 short",
                    ),
                    (
                        "Explain how a population of bacteria becomes resistant to an antibiotic.",
                        [
                            "Random mutation produces some bacteria with resistance.",
                            "The antibiotic kills non-resistant bacteria.",
                            "Resistant bacteria survive, reproduce and pass on the resistance allele.",
                            "Over time the population is mostly resistant.",
                        ],
                        "Mutant resistant bacteria survive the antibiotic, reproduce and pass the resistance allele to their offspring.",
                    ),
                ],
                [
                    "Show the Punnett square and label gametes for genetics calculations.",
                    "Use the full natural selection chain: variation, competition, survival, reproduction, inheritance.",
                    "Learn the definitions of genotype, phenotype, dominant, recessive and allele.",
                ],
                [
                    "Mixing up genotype and phenotype.",
                    "Thinking mutations always cause harm; most are neutral or harmful, but some are beneficial.",
                    "Saying acquired characteristics are inherited.",
                ],
                [
                    ("How many chromosomes are in a human gamete?", "23."),
                    ("What is a gene?", "A section of DNA that codes for a protein."),
                    ("Dominant versus recessive allele?", "A dominant allele shows in the phenotype when present; a recessive allele needs two copies to show."),
                    ("What is natural selection?", "Organisms with advantageous inherited variations survive and reproduce, passing on their alleles."),
                ],
                [
                    (
                        "A heterozygous (Tt) plant is crossed with a short plant (tt). What fraction of offspring are expected to be tall?",
                        ["0%", "25%", "50%", "100%"],
                        "C",
                        "50%",
                        "The cross Tt × tt gives Tt, Tt, tt, tt, so half the offspring are expected to be tall.",
                    ),
                    (
                        "Which is a source of genetic variation?",
                        ["Exercise", "Mutation", "Healthy diet", "Sunlight"],
                        "B",
                        "Mutation",
                        "A mutation is a random change in DNA that can create new alleles.",
                    ),
                    (
                        "Antibiotic resistance in bacteria is an example of:",
                        ["Selective breeding", "Natural selection", "Cloning", "Genetic engineering"],
                        "B",
                        "Natural selection",
                        "Resistant bacteria survive antibiotic treatment and pass on the advantageous allele.",
                    ),
                ],
            ),
        ],
    ),
    _subject(
        "chemistry-0620",
        "Chemistry (0620)",
        "0620",
        "Cambridge IGCSE Chemistry (0620): states of matter, atomic structure and bonding, formulae and moles, acids and salts, redox and electrolysis, rates and equilibrium, and organic chemistry.",
        [
            _topic(
                "states-of-matter",
                "States of matter",
                "Use particle theory to explain solids, liquids, gases, changes of state, diffusion and gas behaviour.",
                [
                    ("Particle model", [
                        "Solids have closely packed particles in fixed positions that vibrate only; liquids have closely packed particles that can slide; gases have widely spaced particles moving randomly.",
                        "Melting, boiling, evaporation and sublimation are physical changes; the particles themselves do not change size.",
                        "Heating increases the kinetic energy of particles; cooling decreases it.",
                    ]),
                    ("Diffusion and gas behaviour", [
                        "Diffusion is the spreading of particles from high to low concentration; lighter gases diffuse faster.",
                        "Gas pressure increases with higher temperature or smaller volume.",
                        "At constant pressure, volume increases with temperature measured in kelvin.",
                    ]),
                ],
                [
                    "Solid to liquid is melting; liquid to gas is boiling or evaporation; gas to liquid is condensation; solid to gas is sublimation.",
                    "At constant temperature, P1V1 = P2V2.",
                    "At constant pressure, V1/T1 = V2/T2, with temperature in kelvin.",
                    "Diffusion is faster at higher temperature and for lighter particles.",
                    "Kelvin = degrees Celsius + 273.",
                ],
                [
                    (
                        "A gas occupies 200 cm³ at 300 K. What volume does it occupy at 450 K at constant pressure?",
                        [
                            "Use V1/T1 = V2/T2.",
                            "V2 = V1 × T2/T1 = 200 × 450/300.",
                            "V2 = 300 cm³.",
                        ],
                        "300 cm³",
                    ),
                    (
                        "Explain why a smell spreads faster in a warm room.",
                        [
                            "Warm air gives particles more kinetic energy.",
                            "Particles move faster and collide more often.",
                            "The rate of diffusion increases, so the smell reaches the room faster.",
                        ],
                        "Particles have more kinetic energy and move faster, so diffusion is quicker.",
                    ),
                ],
                [
                    "Convert temperatures to kelvin in gas calculations.",
                    "Use particle diagrams to explain changes of state.",
                    "Say that particles gain energy and move more; do not say that particles expand.",
                ],
                [
                    "Saying particles expand when heated; the particles stay the same size.",
                    "Using degrees Celsius in gas law calculations.",
                    "Thinking diffusion only happens in gases; it also happens in liquids.",
                ],
                [
                    ("What is sublimation?", "A solid turning directly into a gas without becoming a liquid."),
                    ("Gas law at constant temperature?", "P1V1 = P2V2."),
                    ("How do you convert degrees Celsius to kelvin?", "Add 273."),
                    ("Why does gas pressure rise with temperature?", "Particles gain kinetic energy and hit the container walls harder and more often."),
                ],
                [
                    (
                        "Which describes particles in a liquid?",
                        ["Far apart, moving randomly", "Closely packed but able to slide past each other", "Fixed in a regular lattice", "Not moving at all"],
                        "B",
                        "Closely packed but able to slide past each other",
                        "Liquid particles are close together but are not held in fixed positions.",
                    ),
                    (
                        "A gas at 100 kPa in 300 cm³ is compressed to 100 cm³ at constant temperature. What is the new pressure?",
                        ["33 kPa", "100 kPa", "200 kPa", "300 kPa"],
                        "D",
                        "300 kPa",
                        "P2 = P1V1/V2 = 100 × 300/100 = 300 kPa.",
                    ),
                    (
                        "Which change of state is evaporation?",
                        ["Liquid to gas", "Gas to liquid", "Solid to liquid", "Gas to solid"],
                        "A",
                        "Liquid to gas",
                        "Evaporation is a liquid changing into a gas at the surface.",
                    ),
                ],
            ),
            _topic(
                "atomic-structure-bonding",
                "Atomic structure and bonding",
                "Describe atomic structure, isotopes, electron arrangements, ionic and covalent bonding, and metallic structure.",
                [
                    ("Atomic structure", [
                        "Atoms have a central nucleus of protons and neutrons surrounded by electrons in shells.",
                        "Proton number equals the number of electrons in a neutral atom; mass number equals protons plus neutrons.",
                        "Isotopes are atoms of the same element with different numbers of neutrons; electron arrangement determines chemical properties.",
                    ]),
                    ("Bonding", [
                        "Ionic bonding: metal atoms lose electrons to form positive ions and non-metal atoms gain electrons to form negative ions.",
                        "Covalent bonding: non-metal atoms share pairs of electrons.",
                        "Metallic bonding: positive ions in a lattice with delocalised electrons, which explains conductivity and malleability.",
                    ]),
                ],
                [
                    "Proton relative mass 1 and charge +1; neutron mass 1 and charge 0; electron mass negligible and charge -1.",
                    "Ionic compounds have high melting points and conduct when molten or dissolved.",
                    "Giant covalent structures such as diamond and silicon dioxide have high melting points; graphite conducts electricity.",
                    "Simple molecular substances have weak intermolecular forces and low melting points.",
                    "Isotopes have the same chemical properties but different physical properties such as density.",
                ],
                [
                    (
                        "Sodium reacts with chlorine to form sodium chloride. Explain the bonding.",
                        [
                            "A sodium atom loses one electron to form Na+.",
                            "A chlorine atom gains one electron to form Cl-.",
                            "Oppositely charged ions attract strongly in a giant ionic lattice.",
                        ],
                        "Electron transfer forms Na+ and Cl- ions held by strong electrostatic attraction in a giant ionic lattice.",
                    ),
                    (
                        "Why does graphite conduct electricity while diamond does not?",
                        [
                            "Graphite has layers of carbon atoms with one delocalised electron per atom.",
                            "Delocalised electrons can move along the layers and carry charge.",
                            "Diamond has all four outer electrons in covalent bonds, so it has no free electrons.",
                        ],
                        "Graphite has delocalised electrons between layers; diamond has no free electrons.",
                    ),
                ],
                [
                    "Draw dot-and-cross diagrams showing outer shells only.",
                    "For ionic bonding, state the strong electrostatic attraction between oppositely charged ions.",
                    "Explain conductivity using mobile ions or delocalised electrons.",
                ],
                [
                    "Confusing mass number with relative atomic mass.",
                    "Saying covalent bonds involve transfer of electrons.",
                    "Thinking simple molecular substances have giant structures.",
                ],
                [
                    ("What is an isotope?", "Atoms of the same element with the same proton number but different neutron numbers."),
                    ("What holds ionic compounds together?", "Strong electrostatic attraction between oppositely charged ions."),
                    ("Why does graphite conduct electricity?", "It has delocalised electrons between its layers."),
                    ("What element has electron arrangement 2,8,7?", "Chlorine: seven outer electrons and group VII."),
                ],
                [
                    (
                        "An atom has 11 protons and 12 neutrons. What is its mass number?",
                        ["11", "12", "23", "1"],
                        "C",
                        "23",
                        "Mass number = protons + neutrons = 11 + 12 = 23.",
                    ),
                    (
                        "Which bonding involves sharing electrons?",
                        ["Ionic", "Covalent", "Metallic", "Electrostatic"],
                        "B",
                        "Covalent",
                        "Covalent bonds form when non-metal atoms share pairs of electrons.",
                    ),
                    (
                        "Which property is typical of ionic compounds?",
                        ["Low melting point", "Conduct electricity when solid", "Conduct electricity when molten or dissolved", "Exist as small molecules"],
                        "C",
                        "Conduct electricity when molten or dissolved",
                        "When molten or dissolved, the ions are free to move and carry charge.",
                    ),
                ],
            ),
            _topic(
                "formulae-equations-moles",
                "Formulae, equations and the mole",
                "Write formulae and balanced equations, calculate relative masses, reacting quantities and empirical formulae.",
                [
                    ("Formulae and equations", [
                        "A chemical formula shows the ratio of atoms; balanced equations have equal numbers of each atom on both sides.",
                        "State symbols are (s), (l), (g) and (aq).",
                        "Relative atomic mass (Ar) and relative molecular mass (Mr) are sums of atomic masses.",
                    ]),
                    ("The mole", [
                        "One mole contains 6.02 × 10^23 particles, the Avogadro constant.",
                        "Moles = mass ÷ molar mass; mole ratios from balanced equations give reacting amounts.",
                        "Percentage yield = actual yield ÷ theoretical yield × 100; empirical formula is the simplest whole-number ratio of atoms.",
                    ]),
                ],
                [
                    "Moles n = mass m ÷ molar mass Mr.",
                    "Concentration = moles ÷ volume in dm³ (mol/dm³).",
                    "Volume of gas at r.t.p. = moles × 24 dm³.",
                    "Percentage yield = actual yield ÷ theoretical yield × 100.",
                    "Avogadro constant = 6.02 × 10^23 particles per mole.",
                ],
                [
                    (
                        "Calculate the mass of 0.5 mol of water (Mr = 18).",
                        [
                            "Use m = n × Mr.",
                            "m = 0.5 × 18.",
                            "m = 9 g.",
                        ],
                        "9 g",
                    ),
                    (
                        "Balance the equation H2 + O2 → H2O.",
                        [
                            "Count atoms: two H2 molecules give four hydrogen atoms and one O2 gives two oxygen atoms.",
                            "Use two water molecules to balance the oxygen and hydrogen.",
                            "The balanced equation is 2H2 + O2 → 2H2O.",
                        ],
                        "2H2 + O2 → 2H2O",
                    ),
                ],
                [
                    "Balance equations using coefficients, never by changing subscripts.",
                    "Always show units and convert cm³ to dm³ by dividing by 1000 in concentration calculations.",
                    "Round final answers only at the end of a calculation.",
                ],
                [
                    "Forgetting to balance oxygen atoms in combustion equations.",
                    "Using cm³ instead of dm³ in concentration calculations.",
                    "Mixing up moles and mass.",
                ],
                [
                    ("Formula for moles?", "Moles = mass ÷ molar mass."),
                    ("Molar volume of a gas at r.t.p.?", "24 dm³ per mole."),
                    ("Percentage yield formula?", "Actual yield ÷ theoretical yield × 100."),
                    ("What is empirical formula?", "The simplest whole-number ratio of atoms in a compound."),
                ],
                [
                    (
                        "How many moles are in 44 g of CO2 (Mr = 44)?",
                        ["0.5 mol", "1 mol", "2 mol", "44 mol"],
                        "B",
                        "1 mol",
                        "n = m ÷ Mr = 44 ÷ 44 = 1 mol.",
                    ),
                    (
                        "What volume does 2 mol of gas occupy at r.t.p.?",
                        ["12 dm³", "24 dm³", "48 dm³", "2 dm³"],
                        "C",
                        "48 dm³",
                        "Volume = moles × 24 = 2 × 24 = 48 dm³.",
                    ),
                    (
                        "Which equation is balanced?",
                        ["H2 + O2 → H2O", "2H2 + O2 → 2H2O", "H2 + 2O2 → H2O", "2H2 + 2O2 → H2O"],
                        "B",
                        "2H2 + O2 → 2H2O",
                        "It has four hydrogen atoms and two oxygen atoms on each side.",
                    ),
                ],
            ),
            _topic(
                "acids-bases-salts",
                "Acids, bases and salts",
                "Explain pH, neutralisation, indicators, preparation of salts and reactions of acids.",
                [
                    ("Acids and bases", [
                        "Acids produce H+ ions in water and have pH below 7; bases neutralise acids, and alkalis are soluble bases that produce OH- ions.",
                        "Indicators such as litmus, methyl orange, phenolphthalein and universal indicator show acidity or the endpoint of a titration.",
                        "Neutralisation: acid + base → salt + water.",
                    ]),
                    ("Salts and reactions", [
                        "Acid + metal → salt + hydrogen; acid + carbonate → salt + water + carbon dioxide; acid + metal oxide or hydroxide → salt + water.",
                        "Prepare soluble salts by reacting excess insoluble base with acid, then filter and crystallise.",
                        "Prepare insoluble salts by mixing two solutions and filtering the precipitate.",
                    ]),
                ],
                [
                    "pH below 7 is acidic, pH 7 is neutral and pH above 7 is alkaline.",
                    "Acid + metal oxide → salt + water.",
                    "Acid + carbonate → salt + water + carbon dioxide.",
                    "Carbon dioxide turns limewater cloudy.",
                    "Sulfate test: acidify with dilute hydrochloric acid, add barium chloride; a white precipitate forms.",
                ],
                [
                    (
                        "Write the word equation for copper(II) oxide reacting with sulfuric acid.",
                        [
                            "Acid + metal oxide → salt + water.",
                            "Name the salt from the metal and acid: copper(II) sulfate.",
                            "Equation: copper(II) oxide + sulfuric acid → copper(II) sulfate + water.",
                        ],
                        "Copper(II) oxide + sulfuric acid → copper(II) sulfate + water",
                    ),
                    (
                        "A gas turns limewater cloudy. Identify the gas and the reaction that produces it.",
                        [
                            "Limewater turning cloudy is the test for carbon dioxide.",
                            "Acids react with carbonates to produce carbon dioxide.",
                            "Example: hydrochloric acid + calcium carbonate → calcium chloride + water + carbon dioxide.",
                        ],
                        "Carbon dioxide; it forms when an acid reacts with a carbonate.",
                    ),
                ],
                [
                    "Learn the three acid reactions with metals, bases and carbonates.",
                    "Name salts from the metal and acid: hydrochloric acid gives chlorides, sulfuric acid gives sulfates and nitric acid gives nitrates.",
                    "Use excess insoluble base to ensure all the acid reacts before filtering.",
                ],
                [
                    "Saying all bases are alkalis; only soluble bases are alkalis.",
                    "Writing hydrogen as the gas from an acid-carbonate reaction; that reaction gives carbon dioxide.",
                    "Forgetting state symbols in ionic equations.",
                ],
                [
                    ("Acid + metal → ?", "Salt + hydrogen."),
                    ("Acid + carbonate → ?", "Salt + water + carbon dioxide."),
                    ("What is an alkali?", "A soluble base that produces hydroxide ions in water."),
                    ("Test for carbon dioxide?", "Bubble it through limewater; the limewater turns cloudy."),
                ],
                [
                    (
                        "Which gas is produced when magnesium reacts with hydrochloric acid?",
                        ["Oxygen", "Carbon dioxide", "Hydrogen", "Chlorine"],
                        "C",
                        "Hydrogen",
                        "A metal reacting with an acid produces a salt and hydrogen gas.",
                    ),
                    (
                        "What is the pH of a neutral solution at 25 °C?",
                        ["0", "7", "10", "14"],
                        "B",
                        "7",
                        "Pure water and neutral solutions have pH 7 at 25 °C.",
                    ),
                    (
                        "Which salt forms when nitric acid reacts with potassium hydroxide?",
                        ["Potassium chloride", "Potassium nitrate", "Potassium sulfate", "Potassium carbonate"],
                        "B",
                        "Potassium nitrate",
                        "Nitric acid produces nitrate salts during neutralisation.",
                    ),
                ],
            ),
            _topic(
                "redox-electrolysis",
                "Redox and electrolysis",
                "Identify oxidation and reduction, explain electrolysis and predict products using ions and electrode reactions.",
                [
                    ("Redox", [
                        "Oxidation is loss of electrons and reduction is gain of electrons (OIL RIG).",
                        "An oxidising agent gains electrons and is reduced; a reducing agent loses electrons and is oxidised.",
                        "Changes in oxidation state show redox; oxidation numbers increase during oxidation.",
                    ]),
                    ("Electrolysis", [
                        "Electrolysis decomposes a molten or aqueous ionic compound using direct current.",
                        "At the cathode (negative electrode), cations gain electrons and are reduced; at the anode (positive), anions lose electrons and are oxidised.",
                        "In aqueous solutions, products depend on ion competition; for example, concentrated sodium chloride solution gives hydrogen at the cathode and chlorine at the anode.",
                    ]),
                ],
                [
                    "OIL RIG: Oxidation Is Loss, Reduction Is Gain of electrons.",
                    "Cathode is the site of reduction; anode is the site of oxidation.",
                    "The anode is positive in electrolysis and attracts anions.",
                    "Electrolysis of molten lead(II) bromide gives lead at the cathode and bromine at the anode.",
                    "Electrolysis of water gives hydrogen at the cathode and oxygen at the anode in a 2:1 volume ratio.",
                ],
                [
                    (
                        "Explain why electrolysis of molten lead(II) bromide produces lead at the cathode.",
                        [
                            "The cathode is negative and attracts positive Pb2+ ions.",
                            "Pb2+ ions gain two electrons, which is reduction.",
                            "Lead atoms form at the cathode: Pb2+ + 2e- → Pb.",
                        ],
                        "Pb2+ ions are reduced at the negative cathode by gaining electrons to form lead.",
                    ),
                    (
                        "Identify the substance oxidised in: Zn + Cu2+ → Zn2+ + Cu.",
                        [
                            "Zinc changes from oxidation state 0 to +2, so it loses electrons.",
                            "Copper ions gain electrons and are reduced.",
                            "Oxidation is loss of electrons, so zinc is oxidised.",
                        ],
                        "Zinc is oxidised.",
                    ),
                ],
                [
                    "Use OIL RIG to check which species is oxidised or reduced.",
                    "Write electrode half-equations and balance charge with electrons.",
                    "For aqueous electrolysis, check the reactivity series and concentration before predicting products.",
                ],
                [
                    "Saying reduction is only gain of oxygen; in redox, reduction is gain of electrons.",
                    "Mixing up cathode and anode products.",
                    "Forgetting that aqueous electrolysis can produce hydrogen instead of a metal.",
                ],
                [
                    ("What does OIL RIG stand for?", "Oxidation Is Loss; Reduction Is Gain of electrons."),
                    ("Product at the cathode in molten lead(II) bromide?", "Lead."),
                    ("Which ion is oxidised during electrolysis?", "The negative ion (anion), at the anode."),
                    ("What is the anode in electrolysis?", "The positive electrode."),
                ],
                [
                    (
                        "At which electrode do cations gain electrons?",
                        ["Anode", "Cathode", "Both electrodes", "Neither electrode"],
                        "B",
                        "Cathode",
                        "Cations are positive ions and move to the negative cathode, where they gain electrons.",
                    ),
                    (
                        "Which species is reduced in: Fe2+ + Zn → Fe + Zn2+?",
                        ["Fe2+", "Zn", "Fe", "Zn2+"],
                        "A",
                        "Fe2+",
                        "Fe2+ gains electrons to form Fe, so Fe2+ is reduced.",
                    ),
                    (
                        "What is produced at the anode during electrolysis of molten lead(II) bromide?",
                        ["Lead", "Bromine", "Hydrogen", "Oxygen"],
                        "B",
                        "Bromine",
                        "Bromide ions are oxidised at the anode to form bromine.",
                    ),
                ],
            ),
            _topic(
                "rates-equilibrium",
                "Rates of reaction and equilibrium",
                "Explain collision theory, factors affecting rate, reversible reactions and the effect of changing conditions on equilibrium.",
                [
                    ("Rates of reaction", [
                        "Reaction rate increases when particles collide more often and with more energy.",
                        "Factors affecting rate include temperature, concentration or pressure, surface area and catalysts.",
                        "Catalysts lower activation energy, increasing the proportion of successful collisions.",
                    ]),
                    ("Equilibrium", [
                        "Reversible reactions reach dynamic equilibrium when forward and reverse rates are equal in a closed system.",
                        "Le Chatelier's principle: changing conditions shifts equilibrium in the direction that opposes the change.",
                        "Increasing temperature shifts equilibrium in the endothermic direction; increasing pressure shifts it toward fewer gas molecules.",
                    ]),
                ],
                [
                    "Rate = amount of reactant used or product formed ÷ time.",
                    "Higher temperature increases both collision frequency and collision energy.",
                    "Catalysts lower activation energy and are not used up.",
                    "For N2 + 3H2 ⇌ 2NH3, the forward reaction is exothermic; high temperature favours the reverse reaction.",
                    "At equilibrium, reactant concentrations stay constant while both reactions continue.",
                ],
                [
                    (
                        "Explain why powdered calcium carbonate reacts faster than lumps of the same mass.",
                        [
                            "Powder has a larger surface area.",
                            "More reactant particles are exposed to collisions with acid.",
                            "Collision frequency increases, so the reaction rate increases.",
                        ],
                        "Powder has a larger surface area, so collisions with acid are more frequent and the rate is faster.",
                    ),
                    (
                        "For N2 + 3H2 ⇌ 2NH3 (exothermic forward), what happens to the ammonia yield when pressure increases?",
                        [
                            "Increasing pressure shifts equilibrium toward the side with fewer gas molecules.",
                            "The left side has four moles of gas and the right side has two moles.",
                            "Equilibrium shifts right, increasing the yield of ammonia.",
                        ],
                        "It increases; equilibrium shifts to the right where there are fewer gas molecules.",
                    ),
                ],
                [
                    "For rate questions, always link the factor to collision frequency or collision energy.",
                    "For equilibrium questions, compare gas moles on each side before answering.",
                    "State that concentration stays constant at equilibrium, not that the reaction stops.",
                ],
                [
                    "Saying a catalyst increases the yield at equilibrium; it only changes the rate.",
                    "Saying equilibrium means the reaction has stopped.",
                    "Forgetting that increasing temperature favours the endothermic direction.",
                ],
                [
                    ("What does a catalyst do?", "Lowers activation energy and increases the rate without being used up."),
                    ("What is dynamic equilibrium?", "Forward and reverse reactions occur at equal rates with constant concentrations."),
                    ("Effect of higher pressure on a reaction that produces fewer gas moles?", "Shifts equilibrium toward the side with fewer gas molecules."),
                    ("Rate formula?", "Amount of reactant used or product formed ÷ time."),
                ],
                [
                    (
                        "Which change does not increase the rate of reaction between marble chips and acid?",
                        ["Powdering the chips", "Heating the acid", "Increasing acid concentration", "Adding water to dilute the acid"],
                        "D",
                        "Adding water to dilute the acid",
                        "Diluting lowers concentration, so collisions are less frequent and the rate falls.",
                    ),
                    (
                        "What does a catalyst do to activation energy?",
                        ["Increases it", "Lowers it", "Leaves it unchanged", "Removes it completely"],
                        "B",
                        "Lowers it",
                        "A catalyst provides an alternative pathway with lower activation energy.",
                    ),
                    (
                        "For an exothermic reversible reaction, increasing temperature shifts equilibrium:",
                        ["Forward, increasing products", "Backward, increasing reactants", "No change", "Only if pressure changes"],
                        "B",
                        "Backward, increasing reactants",
                        "The reverse reaction is endothermic and is favoured by higher temperature.",
                    ),
                ],
            ),
            _topic(
                "organic-chemistry",
                "Organic chemistry",
                "Recognise homologous series and functional groups, and describe key reactions of alkanes, alkenes, alcohols and carboxylic acids.",
                [
                    ("Homologous series", [
                        "Alkanes (CnH2n+2) are saturated with single bonds; alkenes (CnH2n) have one C=C double bond.",
                        "Alcohols contain the -OH functional group; carboxylic acids contain -COOH.",
                        "Fractional distillation separates crude oil into fractions by boiling point.",
                    ]),
                    ("Reactions", [
                        "Alkanes burn in excess oxygen to give carbon dioxide and water; incomplete combustion also gives carbon monoxide and soot.",
                        "Alkenes decolourise bromine water from orange-brown to colourless and undergo addition reactions.",
                        "Ethanol is made by fermentation of glucose with yeast or by hydration of ethene; carboxylic acids react with alcohols to form esters.",
                    ]),
                ],
                [
                    "Alkanes have general formula CnH2n+2; alkenes have CnH2n.",
                    "Bromine water test: alkenes decolourise orange-brown bromine water; alkanes do not.",
                    "Fermentation: glucose → ethanol + carbon dioxide with yeast at about 37 °C without oxygen.",
                    "Ethene + steam → ethanol with a phosphoric acid catalyst.",
                    "Carboxylic acid + alcohol → ester + water.",
                ],
                [
                    (
                        "Distinguish between ethane and ethene using one chemical test.",
                        [
                            "Add bromine water to each substance.",
                            "Ethene has a C=C double bond and decolourises orange-brown bromine water.",
                            "Ethane is saturated and leaves bromine water coloured.",
                        ],
                        "Ethene decolourises bromine water; ethane does not.",
                    ),
                    (
                        "Write the equation for complete combustion of methane.",
                        [
                            "Methane is CH4.",
                            "Complete combustion needs oxygen and produces carbon dioxide and water.",
                            "Balance the equation: CH4 + 2O2 → CO2 + 2H2O.",
                        ],
                        "CH4 + 2O2 → CO2 + 2H2O",
                    ),
                ],
                [
                    "Learn the general formulas and the bromine water test for alkenes.",
                    "Name the first four alkanes: methane, ethane, propane and butane.",
                    "For esterification, remember acid + alcohol → ester + water.",
                ],
                [
                    "Saying alkenes are saturated; they are unsaturated.",
                    "Confusing fermentation using glucose and yeast with hydration using ethene and steam.",
                    "Writing incomplete combustion products as only carbon dioxide and water.",
                ],
                [
                    ("General formula for alkenes?", "CnH2n."),
                    ("What does the bromine water test show?", "Alkenes decolourise orange-brown bromine water; alkanes do not."),
                    ("Products of fermentation?", "Ethanol and carbon dioxide."),
                    ("What functional group is in carboxylic acids?", "-COOH."),
                ],
                [
                    (
                        "Which compound decolourises bromine water?",
                        ["Ethane", "Ethene", "Methane", "Propane"],
                        "B",
                        "Ethene",
                        "Ethene is an alkene with a C=C double bond and decolourises bromine water.",
                    ),
                    (
                        "Fermentation of glucose produces:",
                        ["Ethanol and oxygen", "Ethanol and carbon dioxide", "Ethene and water", "Carbon dioxide and water only"],
                        "B",
                        "Ethanol and carbon dioxide",
                        "Yeast breaks down glucose into ethanol and carbon dioxide without oxygen.",
                    ),
                    (
                        "Which is the general formula of alkanes?",
                        ["CnH2n", "CnH2n+2", "CnH2n+1OH", "CnH2nO"],
                        "B",
                        "CnH2n+2",
                        "Alkanes are saturated hydrocarbons with general formula CnH2n+2.",
                    ),
                ],
            ),
        ],
    ),
    _subject(
        "physics-0625",
        "Physics (0625)",
        "0625",
        "Cambridge IGCSE Physics (0625): motion and forces, energy, thermal physics, waves, electricity, magnetism and electromagnetism, and atomic and nuclear physics.",
        [
            _topic(
                "motion-forces-momentum",
                "Motion, forces and momentum",
                "Interpret distance-time and speed-time graphs, calculate acceleration and explain forces, momentum and Newton's laws.",
                [
                    ("Motion graphs and equations", [
                        "Speed = distance ÷ time; acceleration = change in velocity ÷ time.",
                        "The gradient of a distance-time graph is speed; the gradient of a speed-time graph is acceleration and the area under it is distance travelled.",
                        "For constant acceleration: v = u + at, s = ut + ½at² and v² = u² + 2as.",
                    ]),
                    ("Forces and momentum", [
                        "Newton's first law: balanced forces give zero acceleration; second law: resultant force = mass × acceleration; third law: equal and opposite forces act on two different bodies.",
                        "Weight = mass × gravitational field strength; on Earth g is about 10 N/kg in IGCSE calculations.",
                        "Momentum = mass × velocity; impulse = force × time = change in momentum; momentum is conserved in collisions.",
                    ]),
                ],
                [
                    "Speed = distance ÷ time.",
                    "Acceleration = (final velocity − initial velocity) ÷ time.",
                    "Resultant force F = ma.",
                    "Momentum p = mv; change in momentum = F × t.",
                    "Area under a speed-time graph = distance travelled.",
                ],
                [
                    (
                        "A car accelerates from 10 m/s to 30 m/s in 5 s. Calculate its acceleration.",
                        [
                            "Use a = (v − u) ÷ t.",
                            "a = (30 − 10) ÷ 5.",
                            "a = 4 m/s².",
                        ],
                        "4 m/s²",
                    ),
                    (
                        "A 2 kg object moving at 3 m/s stops in 0.5 s. Calculate the stopping force.",
                        [
                            "Initial momentum = 2 × 3 = 6 kg m/s; final momentum = 0.",
                            "Change in momentum = 6 kg m/s.",
                            "F = change in momentum ÷ time = 6 ÷ 0.5 = 12 N.",
                        ],
                        "12 N",
                    ),
                ],
                [
                    "Read graph axes carefully: distance-time gradient is speed; speed-time gradient is acceleration.",
                    "Convert km/h to m/s by dividing by 3.6.",
                    "Use Newton's third law to explain pairs of forces acting on different objects.",
                ],
                [
                    "Confusing speed and acceleration.",
                    "Forgetting negative signs for deceleration or reverse direction.",
                    "Saying action and reaction forces act on the same object.",
                ],
                [
                    ("What does the gradient of a distance-time graph show?", "Speed."),
                    ("What does the area under a speed-time graph show?", "Distance travelled."),
                    ("Newton's second law?", "Resultant force = mass × acceleration."),
                    ("Formula for momentum?", "Momentum = mass × velocity."),
                ],
                [
                    (
                        "A cyclist travels 120 m in 20 s. What is the average speed?",
                        ["2.4 m/s", "6 m/s", "20 m/s", "120 m/s"],
                        "B",
                        "6 m/s",
                        "Speed = distance ÷ time = 120 ÷ 20 = 6 m/s.",
                    ),
                    (
                        "Which quantity is the gradient of a speed-time graph?",
                        ["Distance", "Speed", "Acceleration", "Force"],
                        "C",
                        "Acceleration",
                        "The gradient of a speed-time graph gives acceleration.",
                    ),
                    (
                        "A 5 kg ball moves at 4 m/s. What is its momentum?",
                        ["1 kg m/s", "9 kg m/s", "20 kg m/s", "40 kg m/s"],
                        "C",
                        "20 kg m/s",
                        "Momentum = mass × velocity = 5 × 4 = 20 kg m/s.",
                    ),
                ],
            ),
            _topic(
                "energy-work-power",
                "Energy, work and power",
                "Apply conservation of energy and calculate work done, power, efficiency and energy transfers.",
                [
                    ("Energy stores and transfers", [
                        "Energy is stored kinetically, gravitationally, chemically, elastically, thermally, by radiation or electrically.",
                        "Energy is conserved: it is transferred usefully, stored or dissipated to the surroundings.",
                        "Work done = force × distance moved in the direction of the force.",
                    ]),
                    ("Power and efficiency", [
                        "Power = work done ÷ time, measured in watts.",
                        "Kinetic energy = ½mv²; gravitational potential energy = mgh.",
                        "Efficiency = useful output energy ÷ total input energy × 100%.",
                    ]),
                ],
                [
                    "Work done W = Fd.",
                    "Power P = W ÷ t.",
                    "Kinetic energy = ½mv².",
                    "Gravitational potential energy = mgh.",
                    "Efficiency = useful energy output ÷ total energy input × 100%.",
                ],
                [
                    (
                        "A 3 kg book is lifted 2 m. Calculate the gain in gravitational potential energy (g = 10 N/kg).",
                        [
                            "Use Ep = mgh.",
                            "Ep = 3 × 10 × 2.",
                            "Ep = 60 J.",
                        ],
                        "60 J",
                    ),
                    (
                        "A machine uses 500 J of energy and transfers 150 J usefully. Calculate its efficiency.",
                        [
                            "Efficiency = useful output ÷ total input × 100%.",
                            "150 ÷ 500 = 0.3.",
                            "0.3 × 100 = 30%.",
                        ],
                        "30%",
                    ),
                ],
                [
                    "Always identify the energy transfer before choosing a formula.",
                    "Check units: mass in kg, height in m and speed in m/s.",
                    "Efficiency is a percentage and is never greater than 100%.",
                ],
                [
                    "Using weight instead of mass in energy calculations.",
                    "Forgetting to square speed in kinetic energy.",
                    "Mixing up work and power; power includes time.",
                ],
                [
                    ("Work done formula?", "Work done = force × distance."),
                    ("Kinetic energy formula?", "KE = ½mv²."),
                    ("Gravitational potential energy formula?", "GPE = mgh."),
                    ("Power formula?", "Power = work done ÷ time."),
                ],
                [
                    (
                        "A force of 20 N moves a box 5 m. How much work is done?",
                        ["4 J", "25 J", "100 J", "200 J"],
                        "C",
                        "100 J",
                        "Work done = force × distance = 20 × 5 = 100 J.",
                    ),
                    (
                        "What is the kinetic energy of a 2 kg ball moving at 10 m/s?",
                        ["20 J", "100 J", "200 J", "400 J"],
                        "B",
                        "100 J",
                        "KE = ½mv² = ½ × 2 × 10² = 100 J.",
                    ),
                    (
                        "A motor transfers 2000 J in 4 s. What is its power output?",
                        ["500 W", "8000 W", "4 W", "2000 W"],
                        "A",
                        "500 W",
                        "Power = energy ÷ time = 2000 ÷ 4 = 500 W.",
                    ),
                ],
            ),
            _topic(
                "thermal-physics",
                "Thermal physics",
                "Explain particle motion, temperature, internal energy, thermal expansion and heat transfer by conduction, convection and radiation.",
                [
                    ("Thermal concepts", [
                        "Temperature measures the average kinetic energy of particles; internal energy is the total kinetic and potential energy of all particles.",
                        "Heating raises temperature or causes a change of state; specific heat capacity is the energy needed to raise 1 kg by 1 °C.",
                        "Specific latent heat is the energy needed to change the state of 1 kg without a temperature change.",
                    ]),
                    ("Heat transfer", [
                        "Conduction transfers thermal energy by particle vibrations and free electrons in solids.",
                        "Convection transfers thermal energy by density changes in fluids.",
                        "Radiation transfers energy by infrared waves and needs no medium; surface colour and texture affect absorption and emission.",
                    ]),
                ],
                [
                    "Q = mcΔT for heating or cooling.",
                    "Q = mL for a change of state.",
                    "Thermal energy flows from a higher to a lower temperature.",
                    "A heated fluid expands, becomes less dense and rises, creating a convection current.",
                    "Black matt surfaces are good absorbers and emitters of infrared; shiny light surfaces are poor.",
                ],
                [
                    (
                        "Calculate the energy needed to heat 2 kg of water by 30 °C. c = 4200 J/(kg °C).",
                        [
                            "Use Q = mcΔT.",
                            "Q = 2 × 4200 × 30.",
                            "Q = 252,000 J.",
                        ],
                        "252 000 J (252 kJ)",
                    ),
                    (
                        "Explain why a metal spoon in hot soup becomes hot.",
                        [
                            "Metals have free electrons that carry thermal energy quickly.",
                            "Particles vibrate more and pass energy along by conduction.",
                            "Energy transfers from the hot soup to the cooler spoon.",
                        ],
                        "Conduction carries thermal energy through the metal, mainly by free electrons.",
                    ),
                ],
                [
                    "Use Q = mcΔT for temperature changes and Q = mL for state changes.",
                    "For convection, state the density change and the rising or falling motion.",
                    "In radiation questions, compare surface colour and texture.",
                ],
                [
                    "Using Q = mL when the temperature changes.",
                    "Saying heat rises; it is the hot fluid that becomes less dense and rises.",
                    "Confusing temperature with internal energy.",
                ],
                [
                    ("Formula for heating or cooling?", "Q = mcΔT."),
                    ("Formula for a change of state?", "Q = mL."),
                    ("Why do metals conduct well?", "Free electrons transfer thermal energy quickly."),
                    ("Which surface emits infrared best?", "A black, matt surface."),
                ],
                [
                    (
                        "Which method of heat transfer does not require particles or a medium?",
                        ["Conduction", "Convection", "Radiation", "Evaporation"],
                        "C",
                        "Radiation",
                        "Radiation transfers energy by infrared waves and can travel through a vacuum.",
                    ),
                    (
                        "The energy needed to melt 0.5 kg of ice (latent heat 334,000 J/kg) is:",
                        ["167,000 J", "334,000 J", "668,000 J", "668 J"],
                        "A",
                        "167,000 J",
                        "Q = mL = 0.5 × 334,000 = 167,000 J.",
                    ),
                    (
                        "Convection currents occur because heated fluid:",
                        ["Becomes denser and sinks", "Becomes less dense and rises", "Stops moving", "Loses internal energy"],
                        "B",
                        "Becomes less dense and rises",
                        "Heated fluid expands, becomes less dense and rises while cooler fluid sinks.",
                    ),
                ],
            ),
            _topic(
                "waves-light-sound",
                "Waves, light and sound",
                "Describe wave properties, reflection, refraction, diffraction, sound and the electromagnetic spectrum.",
                [
                    ("Wave properties", [
                        "Wave speed = frequency × wavelength (v = fλ).",
                        "Transverse waves vibrate perpendicular to travel, such as light; longitudinal waves vibrate parallel to travel, such as sound.",
                        "Amplitude is maximum displacement; frequency is waves per second in hertz; wavelength is the distance between adjacent crests.",
                    ]),
                    ("Light and sound", [
                        "Reflection follows angle of incidence = angle of reflection; refraction occurs when wave speed changes at a boundary.",
                        "A converging lens forms real or virtual images; dispersion splits white light into a spectrum.",
                        "Sound needs a medium; pitch depends on frequency and loudness on amplitude; echoes are reflected sound.",
                    ]),
                ],
                [
                    "v = fλ and f = 1 ÷ period.",
                    "Light travels at 3.0 × 10^8 m/s in a vacuum.",
                    "Sound travels fastest in solids, slower in liquids and slowest in gases.",
                    "Angle of incidence = angle of reflection.",
                    "Electromagnetic spectrum order: radio, microwave, infrared, visible, ultraviolet, X-rays, gamma rays.",
                ],
                [
                    (
                        "A wave has frequency 50 Hz and wavelength 4 m. Calculate its speed.",
                        [
                            "Use v = fλ.",
                            "v = 50 × 4.",
                            "v = 200 m/s.",
                        ],
                        "200 m/s",
                    ),
                    (
                        "Why can you hear music from a radio across a room but not in a vacuum?",
                        [
                            "Sound is a mechanical wave and needs particles to vibrate.",
                            "A vacuum has no particles, so sound cannot travel through it.",
                            "The radio signal is electromagnetic and can travel through a vacuum, but the sound cannot.",
                        ],
                        "Sound needs a medium, so it cannot travel through a vacuum.",
                    ),
                ],
                [
                    "Convert wavelength to metres before using v = fλ.",
                    "Draw ray diagrams with a normal line for reflection and refraction.",
                    "Remember that sound is longitudinal and light is transverse.",
                ],
                [
                    "Using centimetres instead of metres in wave calculations.",
                    "Saying sound travels faster in gases than in solids.",
                    "Measuring angles from the surface instead of from the normal.",
                ],
                [
                    ("Wave equation?", "v = fλ."),
                    ("What is a transverse wave?", "A wave whose vibrations are perpendicular to the direction of travel."),
                    ("Speed of light in a vacuum?", "3.0 × 10^8 m/s."),
                    ("What determines the pitch of a sound?", "Its frequency."),
                ],
                [
                    (
                        "A wave has frequency 20 Hz and wavelength 3 m. What is its speed?",
                        ["6.7 m/s", "23 m/s", "60 m/s", "0.15 m/s"],
                        "C",
                        "60 m/s",
                        "v = fλ = 20 × 3 = 60 m/s.",
                    ),
                    (
                        "Sound waves are:",
                        ["Transverse", "Longitudinal", "Electromagnetic", "Radio waves"],
                        "B",
                        "Longitudinal",
                        "Sound waves vibrate parallel to their direction of travel.",
                    ),
                    (
                        "The angle of incidence equals:",
                        ["The angle of refraction", "The angle of reflection", "90°", "Twice the angle of reflection"],
                        "B",
                        "The angle of reflection",
                        "The law of reflection states that the angle of incidence equals the angle of reflection.",
                    ),
                ],
            ),
            _topic(
                "electricity-circuits",
                "Electricity and circuits",
                "Analyse current, potential difference and resistance; apply circuit rules and explain electrical power and energy.",
                [
                    ("Current, voltage and resistance", [
                        "Current is the rate of flow of charge; conventional current flows from positive to negative.",
                        "Potential difference is energy transferred per unit charge; resistance = voltage ÷ current.",
                        "Ohm's law: V = IR for a conductor at constant temperature.",
                    ]),
                    ("Circuits and power", [
                        "In series circuits, current is the same everywhere and voltages add; total resistance R = R1 + R2.",
                        "In parallel circuits, voltage is the same across each branch and currents add; total resistance is less than the smallest branch resistance.",
                        "Electrical power P = IV = I²R = V²/R; energy E = Pt = VIt.",
                    ]),
                ],
                [
                    "Charge Q = It.",
                    "V = IR.",
                    "Series resistance: R = R1 + R2.",
                    "Parallel resistance: 1/R = 1/R1 + 1/R2.",
                    "Power P = IV; energy E = Pt.",
                ],
                [
                    (
                        "A 12 V battery is connected to a 4 Ω resistor. Calculate the current.",
                        [
                            "Use I = V ÷ R.",
                            "I = 12 ÷ 4.",
                            "I = 3 A.",
                        ],
                        "3 A",
                    ),
                    (
                        "Two 6 Ω resistors are connected in parallel. Calculate the total resistance.",
                        [
                            "Use 1/R = 1/R1 + 1/R2.",
                            "1/R = 1/6 + 1/6 = 2/6 = 1/3.",
                            "R = 3 Ω.",
                        ],
                        "3 Ω",
                    ),
                ],
                [
                    "In series, current is the same everywhere and voltage is shared.",
                    "In parallel, voltage is the same across each branch and current is shared.",
                    "Use the Ohm's law triangle to rearrange V = IR.",
                ],
                [
                    "Adding resistances in parallel as if they were in series.",
                    "Thinking current is used up around a series circuit.",
                    "Mixing up voltage and current units.",
                ],
                [
                    ("Ohm's law?", "V = IR."),
                    ("Series current rule?", "Current is the same at every point."),
                    ("Parallel voltage rule?", "Voltage is the same across each branch."),
                    ("Power formula using current and voltage?", "P = IV."),
                ],
                [
                    (
                        "A lamp has resistance 5 Ω and current 2 A. What is the voltage across it?",
                        ["2.5 V", "7 V", "10 V", "20 V"],
                        "C",
                        "10 V",
                        "V = IR = 2 × 5 = 10 V.",
                    ),
                    (
                        "Two identical resistors in parallel have total resistance:",
                        ["Double one resistor", "Half one resistor", "Equal to one resistor", "Zero"],
                        "B",
                        "Half one resistor",
                        "Two equal resistors in parallel have total resistance R/2.",
                    ),
                    (
                        "Which quantity is measured in amperes?",
                        ["Voltage", "Current", "Resistance", "Power"],
                        "B",
                        "Current",
                        "Current is measured in amperes (A).",
                    ),
                ],
            ),
            _topic(
                "magnetism-electromagnetism",
                "Magnetism and electromagnetism",
                "Explain magnetic fields, electromagnets, motor effect, electromagnetic induction and transformers.",
                [
                    ("Magnetism and electromagnets", [
                        "Magnets have north and south poles; like poles repel and unlike poles attract; field lines run from north to south outside the magnet.",
                        "A current-carrying wire has a magnetic field; a solenoid is a coil that acts like a bar magnet, and a soft iron core makes an electromagnet.",
                        "Electromagnet strength increases with more turns, larger current and an iron core.",
                    ]),
                    ("Motor, induction and transformers", [
                        "Motor effect: a current-carrying conductor in a magnetic field experiences a force; Fleming's left-hand rule gives the direction.",
                        "Electromagnetic induction: a changing magnetic field or relative motion between a conductor and magnet induces an emf.",
                        "Transformers change alternating voltage; Vp/Vs = Np/Ns; a step-up transformer increases voltage and decreases current.",
                    ]),
                ],
                [
                    "Like poles repel; unlike poles attract.",
                    "Fleming's left-hand rule gives the force direction for motors.",
                    "Ideal transformer equation: Vp/Vs = Np/Ns.",
                    "A step-up transformer has more secondary turns than primary turns.",
                    "Induced current needs relative motion or a changing magnetic field.",
                ],
                [
                    (
                        "A transformer has 100 primary turns and 500 secondary turns. The input voltage is 12 V. Find the ideal output voltage.",
                        [
                            "Use Vp/Vs = Np/Ns.",
                            "Vs = Vp × Ns/Np = 12 × 500/100.",
                            "Vs = 60 V.",
                        ],
                        "60 V",
                    ),
                    (
                        "Explain how to make an electromagnet stronger.",
                        [
                            "Increase the current through the coil.",
                            "Increase the number of turns in the coil.",
                            "Use a soft iron core.",
                        ],
                        "Increase the current, increase the number of turns and use a soft iron core.",
                    ),
                ],
                [
                    "Use Fleming's left-hand rule for motor force and the right-hand rule for generators.",
                    "A step-up transformer increases voltage; a step-down transformer decreases voltage.",
                    "For induction, state that the magnetic field must change.",
                ],
                [
                    "Saying transformers work with direct current; they need alternating current.",
                    "Confusing the motor effect with electromagnetic induction.",
                    "Thinking a stationary magnet induces current in a stationary coil.",
                ],
                [
                    ("Which rule gives the direction of force on a current-carrying wire?", "Fleming's left-hand rule."),
                    ("Transformer equation?", "Vp/Vs = Np/Ns."),
                    ("What is electromagnetic induction?", "Generating an emf when a conductor experiences a changing magnetic field."),
                    ("How do you strengthen an electromagnet?", "Use more turns, a larger current and a soft iron core."),
                ],
                [
                    (
                        "A transformer has Np = 200, Ns = 100 and Vp = 240 V. The ideal Vs is:",
                        ["480 V", "240 V", "120 V", "60 V"],
                        "C",
                        "120 V",
                        "Vs = Vp × Ns/Np = 240 × 100/200 = 120 V.",
                    ),
                    (
                        "The motor effect is the force on:",
                        ["A stationary magnet", "A current-carrying wire in a magnetic field", "A neutral wire only", "An insulator in an electric field"],
                        "B",
                        "A current-carrying wire in a magnetic field",
                        "A conductor carrying current in a magnetic field experiences a force, which is the motor effect.",
                    ),
                    (
                        "A step-up transformer:",
                        ["Increases voltage and decreases current", "Decreases voltage and increases current", "Increases both voltage and current", "Works with direct current"],
                        "A",
                        "Increases voltage and decreases current",
                        "For an ideal transformer, power is conserved, so a larger secondary voltage means a smaller secondary current.",
                    ),
                ],
            ),
            _topic(
                "atomic-nuclear-physics",
                "Atomic and nuclear physics",
                "Describe atomic structure, isotopes, radioactivity, nuclear equations, half-life and radiation safety.",
                [
                    ("Atomic structure and radioactivity", [
                        "Atoms have protons and neutrons in the nucleus and electrons in shells; proton number defines the element and nuclide notation shows mass and proton numbers.",
                        "Radioactive decay is random and spontaneous; alpha, beta and gamma emissions have different penetration and ionising power.",
                        "Isotopes have the same number of protons but different numbers of neutrons; some are unstable and radioactive.",
                    ]),
                    ("Half-life and safety", [
                        "Half-life is the time for half the radioactive nuclei in a sample to decay.",
                        "Alpha is a helium nucleus stopped by paper and strongly ionising; beta is an electron stopped by aluminium; gamma is an electromagnetic wave stopped by thick lead.",
                        "Background radiation comes from rocks, cosmic rays, medical sources and nuclear sources; safety uses shielding, distance and reduced exposure time; fission splits nuclei and fusion joins them.",
                    ]),
                ],
                [
                    "Alpha = 2 protons + 2 neutrons (4/2 He); beta = electron (0/-1 e); gamma = electromagnetic radiation.",
                    "After n half-lives, the fraction remaining is (1/2)^n.",
                    "Alpha is the most ionising but least penetrating; gamma is the least ionising but most penetrating.",
                    "In nuclear equations, mass numbers and charge numbers must balance.",
                    "Fission splits a large nucleus; fusion joins light nuclei, and both release energy.",
                ],
                [
                    (
                        "A sample has a half-life of 5 days. What fraction remains after 15 days?",
                        [
                            "15 days is 3 half-lives.",
                            "Fraction remaining = (1/2)^3.",
                            "The fraction is 1/8.",
                        ],
                        "1/8",
                    ),
                    (
                        "Complete the alpha decay equation: 238/92 U → ? + 4/2 He.",
                        [
                            "Balance the mass number: 238 = A + 4, so A = 234.",
                            "Balance the proton number: 92 = Z + 2, so Z = 90.",
                            "The isotope is thorium-234, 234/90 Th.",
                        ],
                        "234/90 Th",
                    ),
                ],
                [
                    "Balance mass and charge numbers in nuclear equations.",
                    "Learn penetration and ionising power for alpha, beta and gamma radiation.",
                    "For half-life calculations, count the number of half-lives first.",
                ],
                [
                    "Mixing up alpha and beta penetration.",
                    "Thinking radioactive decay is affected by temperature or pressure.",
                    "Forgetting to adjust the proton number in alpha decay.",
                ],
                [
                    ("What is alpha radiation?", "A helium nucleus containing two protons and two neutrons."),
                    ("Which radiation is most penetrating?", "Gamma radiation."),
                    ("What is half-life?", "The time taken for half the radioactive nuclei in a sample to decay."),
                    ("How do you reduce radiation dose?", "Use shielding, increase distance and reduce exposure time."),
                ],
                [
                    (
                        "A radioactive sample has a half-life of 10 days. What fraction remains after 30 days?",
                        ["1/2", "1/4", "1/8", "1/16"],
                        "C",
                        "1/8",
                        "30 days is 3 half-lives, so the fraction remaining is (1/2)^3 = 1/8.",
                    ),
                    (
                        "Which radiation is stopped by a sheet of paper?",
                        ["Alpha", "Beta", "Gamma", "X-rays"],
                        "A",
                        "Alpha",
                        "Alpha particles are stopped by paper because they are relatively large and strongly ionising.",
                    ),
                    (
                        "In beta decay, the nucleus emits:",
                        ["A helium nucleus", "An electron", "A proton", "An X-ray photon"],
                        "B",
                        "An electron",
                        "Beta radiation consists of high-energy electrons emitted from the nucleus.",
                    ),
                ],
            ),
        ],
    ),
    _subject(
        "history-0470",
        "History (0470)",
        "0470",
        "Cambridge IGCSE History (0470): historical source analysis, causes and consequences, change and continuity, international relations, and depth study skills.",
        [
            _topic(
                "source-analysis",
                "Historical source analysis",
                "Assess a source's content, provenance, purpose and reliability, and compare sources using contextual knowledge.",
                [
                    ("Using a source", [
                        "Identify the content: what the source says or shows.",
                        "Identify provenance: who made it, when, where and what type of source it is.",
                        "Consider purpose and audience: why was it made and who was meant to see it?",
                    ]),
                    ("Evaluating sources", [
                        "Reliability depends on purpose, bias, knowledge and context; a biased source can still be useful evidence of attitudes or propaganda.",
                        "Compare sources by content and provenance, and explain reasons for differences.",
                        "For 'how useful' questions, give strengths and limitations and link them to the specific enquiry.",
                    ]),
                ],
                [
                    "Content is what a source says or shows.",
                    "Provenance is the origin of a source: author, date, place and type.",
                    "Purpose is the reason a source was made, such as to persuade, inform or justify.",
                    "Bias is a one-sided presentation that may affect reliability.",
                    "A source is useful when it provides reliable evidence for the specific question, even if it is biased.",
                ],
                [
                    (
                        "A speech by a wartime leader says his country is winning. How useful is it for studying civilian morale? [4]",
                        [
                            "Content: the leader claims the country is winning, showing official messaging.",
                            "Provenance and purpose: a leader's speech aims to raise morale, so it may exaggerate success.",
                            "Usefulness: useful for what civilians were told, but limited as evidence of the real military situation.",
                            "Own knowledge: censorship and propaganda were common in wartime.",
                        ],
                        "Useful for showing official propaganda and messages to civilians, but limited as proof of the real military situation because the leader's purpose was to raise morale.",
                    ),
                    (
                        "Source A blames the government for a famine; Source B blames the weather. Explain why they differ. [4]",
                        [
                            "Compare content: the sources give different causes.",
                            "Consider provenance: the authors may have different purposes or access to information.",
                            "Use own knowledge: famine can have several causes, and a government critic may emphasise policy failures.",
                            "Conclude: different viewpoints and purposes explain the difference.",
                        ],
                        "They differ because the authors have different viewpoints, purposes and evidence; one may be criticising policy while the other focuses on natural causes.",
                    ),
                ],
                [
                    "Answer the specific question, such as 'useful for studying...', not just 'reliable'.",
                    "Use content and provenance together; do not ignore the source text.",
                    "For comparison questions, explain the reason for the difference, not only the difference itself.",
                ],
                [
                    "Saying a biased source is useless; bias can be useful evidence of attitudes.",
                    "Copying the source without using your own knowledge.",
                    "Ignoring the date or author when judging reliability.",
                ],
                [
                    ("What is provenance?", "The origin of a source: author, date, place and type."),
                    ("What is purpose?", "The reason a source was made, such as to persuade, inform or justify."),
                    ("Can a biased source still be useful?", "Yes, for example as evidence of the author's views or propaganda."),
                    ("What do you consider for 'how useful' questions?", "Content, provenance, purpose, reliability and relevance to the specific question."),
                ],
                [
                    (
                        "Which is part of a source's provenance?",
                        ["Its tone", "Its author and date", "The student's opinion", "The number of paragraphs"],
                        "B",
                        "Its author and date",
                        "Provenance covers who made the source, when and where.",
                    ),
                    (
                        "A government poster encourages citizens to grow food. Its main purpose is likely to:",
                        ["Record accurate statistics", "Persuade people to support the war effort", "Entertain readers", "Criticise the government"],
                        "B",
                        "Persuade people to support the war effort",
                        "Posters are designed to influence behaviour and attitudes.",
                    ),
                    (
                        "Why do two historians often disagree about the same event?",
                        ["One must be lying", "They may use different evidence and interpret causes differently", "History has no evidence", "Only one can be right"],
                        "B",
                        "They may use different evidence and interpret causes differently",
                        "Historians select evidence and make interpretations, so their conclusions can differ.",
                    ),
                ],
            ),
            _topic(
                "causation-consequence",
                "Causes and consequences",
                "Construct supported explanations that distinguish long-term, short-term and trigger causes and evaluate consequences.",
                [
                    ("Explaining causes", [
                        "Causes can be long-term background conditions, short-term events and immediate triggers.",
                        "A strong answer ranks causes and explains links between them.",
                        "Use precise evidence and dates to support each cause.",
                    ]),
                    ("Explaining consequences", [
                        "Consequences can be short-term or long-term, intended or unintended, and positive or negative for different groups.",
                        "Assess importance by comparing impact and duration.",
                        "For 'how important' or 'to what extent' questions, argue both sides and reach a judgement.",
                    ]),
                ],
                [
                    "Long-term cause: a factor that develops over many years.",
                    "Short-term cause: an event shortly before the outcome.",
                    "Trigger: the immediate event that sets off change.",
                    "Consequence: an outcome or result of an event.",
                    "A strong judgement weighs causes or consequences against each other using clear criteria.",
                ],
                [
                    (
                        "Explain why a revolution broke out in Russia in 1917. Give two linked causes. [4]",
                        [
                            "Long-term cause: widespread poverty and inequality under tsarist rule.",
                            "Short-term cause: food shortages and military losses in the First World War.",
                            "Link: war made existing hardship worse and weakened government authority.",
                            "Consequence: the tsar abdicated and a provisional government took over.",
                        ],
                        "Long-term inequality combined with short-term war hardship and food shortages destroyed faith in the tsar and triggered revolution.",
                    ),
                    (
                        "To what extent was the Treaty of Versailles responsible for later conflict? [4]",
                        [
                            "Explain how the treaty caused resentment, reparations and military limits.",
                            "Acknowledge other causes such as the Depression and the rise of aggressive leaders.",
                            "Weigh: the treaty contributed but did not alone cause conflict.",
                            "Conclude with a clear judgement.",
                        ],
                        "The treaty contributed strongly to resentment and instability, but other factors such as economic crisis and aggressive leadership also mattered, so it was not solely responsible.",
                    ),
                ],
                [
                    "Use words such as 'long-term', 'short-term' and 'trigger' explicitly.",
                    "For extended answers, rank causes and show links between them.",
                    "Make a clear concluding judgement for 'to what extent' questions.",
                ],
                [
                    "Listing causes without explaining how they led to the outcome.",
                    "Writing a narrative with no analysis.",
                    "Giving personal opinion without evidence.",
                ],
                [
                    ("What is a trigger cause?", "The immediate event that sets off a change."),
                    ("Why distinguish long-term and short-term causes?", "To explain how background conditions and immediate events combined."),
                    ("What is an unintended consequence?", "An outcome that was not planned or expected by the people involved."),
                    ("How do you answer a 'to what extent' question?", "Argue both sides and reach a supported judgement."),
                ],
                [
                    (
                        "Which is the best example of a long-term cause of a war?",
                        ["A single assassination", "Years of rivalry over trade and territory", "A newspaper headline on the day of war", "A border incident"],
                        "B",
                        "Years of rivalry over trade and territory",
                        "Long-term causes develop over years before the outbreak of war.",
                    ),
                    (
                        "Which phrase best analyses a consequence?",
                        ["'It happened in 1914.'", "'It led to inflation, which weakened the government's support.'", "'Some people were unhappy.'", "'It was a big event.'"],
                        "B",
                        "'It led to inflation, which weakened the government's support.'",
                        "It explains a specific effect and links it to another outcome.",
                    ),
                    (
                        "A strong 'how important' answer should:",
                        ["List every fact known", "Weigh factors against each other and judge", "Only describe one cause", "Avoid using evidence"],
                        "B",
                        "Weigh factors against each other and judge",
                        "Importance questions need comparison and a supported conclusion.",
                    ),
                ],
            ),
            _topic(
                "change-continuity",
                "Change and continuity",
                "Explain what changed and what remained consistent over time, using accurate evidence and chronology.",
                [
                    ("Change and continuity", [
                        "Change means what altered over a period; continuity means what stayed the same.",
                        "Changes can be political, economic, social, cultural or technological, and affect groups differently.",
                        "Explain the extent, speed and depth of change rather than only listing events.",
                    ]),
                    ("Using evidence", [
                        "Use dates and chronology to show direction over time.",
                        "Compare a period before and after a turning point.",
                        "Support claims with specific examples and judge the overall extent of change.",
                    ]),
                ],
                [
                    "Change: something is different after a period of time.",
                    "Continuity: something remained the same.",
                    "Turning point: a moment when significant change begins or accelerates.",
                    "Short-term change may not last; long-term change affects structures and everyday life.",
                    "The extent of change can be judged using political, economic and social criteria.",
                ],
                [
                    (
                        "Explain one change and one continuity for women in Britain during the First World War. [4]",
                        [
                            "Change: many women took jobs in factories and transport, gaining income and confidence.",
                            "Continuity: most women still had lower pay and limited political rights.",
                            "Evidence: munitions factories employed many women, but the vote was still restricted before 1918.",
                            "Judgement: significant wartime economic change with continuing limits.",
                        ],
                        "Many women took on war jobs and gained new responsibilities, but lower pay and limited political rights continued.",
                    ),
                    (
                        "Which statement shows continuity in education over the period?",
                        [
                            "Define continuity: something that stayed the same over time.",
                            "Check each statement for change versus continuation.",
                            "Basic literacy and obedience remained the main focus, so that shows continuity.",
                        ],
                        "Most children still learned basic literacy and obedience.",
                    ),
                ],
                [
                    "Always pair change with evidence and continuity with evidence.",
                    "Think about different groups: change for one group may mean continuity for another.",
                    "Use 'to some extent' when change was partial.",
                ],
                [
                    "Assuming everything changed after a major event.",
                    "Describing change without judging how much changed or for whom.",
                    "Ignoring chronology.",
                ],
                [
                    ("What is continuity?", "A factor that stays the same over a period of time."),
                    ("What is a turning point?", "A moment when significant change begins or speeds up."),
                    ("How can you show change across time?", "Compare evidence from before and after the turning point."),
                    ("Why consider different groups?", "Change affects different groups in different ways."),
                ],
                [
                    (
                        "Which is an example of continuity over a long period?",
                        ["A new government is elected", "Taxes rise sharply", "Land ownership stays in the same wealthy families", "A new technology appears"],
                        "C",
                        "Land ownership stays in the same wealthy families",
                        "It describes a pattern that remains unchanged over time.",
                    ),
                    (
                        "Which sentence best explains the extent of change?",
                        ["'The revolution changed everything overnight.'", "'The revolution brought major political change, but land and family life changed slowly.'", "'Things were different afterwards.'", "'The revolution happened in 1789.'"],
                        "B",
                        "'The revolution brought major political change, but land and family life changed slowly.'",
                        "It judges how much changed in different areas of life.",
                    ),
                    (
                        "Why compare a period before and after a turning point?",
                        ["To prove nothing changed", "To measure and explain what changed and what stayed the same", "To list dates", "To avoid using evidence"],
                        "B",
                        "To measure and explain what changed and what stayed the same",
                        "Comparison shows the extent of change and continuity.",
                    ),
                ],
            ),
            _topic(
                "international-relations",
                "International relations",
                "Investigate causes, events and consequences of international tensions and cooperation within the selected syllabus depth study.",
                [
                    ("Causes of tension", [
                        "Tension often grows from rivalry over territory, resources, alliances, military build-up and national prestige.",
                        "Alliances can deter conflict but can also turn local disputes into wider wars.",
                        "Use treaties and crises as evidence, with specific events and dates.",
                    ]),
                    ("Events and consequences", [
                        "Trace how a crisis escalated or was resolved.",
                        "Assess consequences for different countries and for long-term stability.",
                        "For extended answers, weigh long-term and short-term causes and evaluate responsibility.",
                    ]),
                ],
                [
                    "Alliance: an agreement between states for mutual support, often military.",
                    "Imperialism: building overseas empires and competing for territory or influence.",
                    "Militarism: growing military power and an arms race.",
                    "Nationalism: strong pride and loyalty to one's nation.",
                    "Crisis: a dangerous event that could lead to war.",
                ],
                [
                    (
                        "Explain how alliances turned a regional dispute into a wider war in 1914. [4]",
                        [
                            "A regional dispute between Austria-Hungary and Serbia involved alliance commitments.",
                            "Russia supported Serbia, Germany supported Austria-Hungary, and France and Britain were drawn in.",
                            "Mobilisation plans made escalation rapid.",
                            "Consequence: war spread across Europe.",
                        ],
                        "Alliance promises meant that a conflict between Austria-Hungary and Serbia pulled in Russia, Germany, France and Britain, widening the war.",
                    ),
                    (
                        "Why did a crisis lead to tension between two countries?",
                        [
                            "Identify the underlying rivalry, such as overlapping territorial claims.",
                            "Explain how military links or alliances made the dispute more dangerous.",
                            "Link this to the crisis: a local incident could now draw in allies.",
                        ],
                        "Overlapping claims and military links made a local crisis more likely to escalate.",
                    ),
                ],
                [
                    "Use specific examples: treaties, crises, alliances and dates.",
                    "Consider the aims and fears of several powers, not only one side.",
                    "End extended answers with a judgement about importance.",
                ],
                [
                    "Blaming one country without evidence.",
                    "Confusing alliances with treaties that settle disputes.",
                    "Writing a story of events instead of explaining causes and consequences.",
                ],
                [
                    ("What is an alliance?", "An agreement between states for mutual support, often military."),
                    ("What is militarism?", "A focus on building strong armed forces and using military power."),
                    ("Why can alliances increase the risk of war?", "They can pull multiple countries into a local conflict."),
                    ("What is imperialism?", "The policy of extending a country's power by acquiring territory or influence."),
                ],
                [
                    (
                        "Which factor best describes an arms race?",
                        ["Countries reducing armies", "Countries competing to build larger and stronger armed forces", "A treaty banning weapons", "An alliance between rivals"],
                        "B",
                        "Countries competing to build larger and stronger armed forces",
                        "An arms race is competition to build up military power.",
                    ),
                    (
                        "What did the alliance system do in 1914?",
                        ["Prevented all war", "Helped contain the conflict to one region", "Turned a regional dispute into a wider European war", "Ended the war quickly"],
                        "C",
                        "Turned a regional dispute into a wider European war",
                        "Alliance commitments drew several great powers into the conflict.",
                    ),
                    (
                        "Which is a short-term cause of a crisis?",
                        ["A long-standing alliance", "A border incident or assassination", "Industrial competition over decades", "Historical rivalry"],
                        "B",
                        "A border incident or assassination",
                        "Short-term causes occur close to the event that follows.",
                    ),
                ],
            ),
            _topic(
                "depth-study",
                "Depth study skills",
                "Build precise contextual knowledge and balanced arguments about key individuals, developments and turning points in the chosen depth study.",
                [
                    ("Building knowledge", [
                        "A depth study focuses on a specific country, region or theme; learn key individuals, events, causes, consequences and dates.",
                        "Link the depth study to wider themes such as change, continuity and international relations.",
                        "Use precise evidence rather than general statements.",
                    ]),
                    ("Writing strong answers", [
                        "Plan clear points with evidence and explanation.",
                        "For essay questions, argue a line of reasoning with balanced evidence.",
                        "Address counterarguments and reach a supported conclusion.",
                    ]),
                ],
                [
                    "A depth study is a focused study of a particular society, country or event.",
                    "Key individuals can shape events, but wider causes also matter.",
                    "A balanced argument includes evidence for and against a view.",
                    "A conclusion should answer the question directly.",
                    "Chronology helps explain causes and consequences in sequence.",
                ],
                [
                    (
                        "To what extent was one individual responsible for a major change in your depth study? [4]",
                        [
                            "Identify the individual and name a specific action.",
                            "Explain how that action led to change.",
                            "Acknowledge wider factors such as economic or social conditions.",
                            "Reach a judgement on extent.",
                        ],
                        "The individual played an important role by initiating action, but wider conditions made the change possible, so responsibility was shared.",
                    ),
                    (
                        "Why use precise evidence in a depth study essay?",
                        [
                            "State the purpose of evidence in history: it supports an argument.",
                            "Precise names, dates and events show accurate knowledge.",
                            "Evidence makes a claim convincing rather than just an opinion.",
                        ],
                        "It supports arguments and demonstrates accurate historical knowledge.",
                    ),
                ],
                [
                    "Plan each paragraph around one point with evidence.",
                    "Include key terms, names and dates accurately.",
                    "Keep the whole question in view when writing the conclusion.",
                ],
                [
                    "Writing everything known about the topic without answering the question.",
                    "Making general claims with no evidence.",
                    "Ignoring counterarguments.",
                ],
                [
                    ("What is a depth study?", "A focused study of a particular country, region, theme or event in history."),
                    ("Why use precise evidence?", "It supports your argument and shows accurate historical knowledge."),
                    ("What should a conclusion do?", "Answer the question directly and summarise your judgement."),
                    ("Why consider wider factors?", "Individuals act within economic, social and political conditions that shape change."),
                ],
                [
                    (
                        "What makes an essay answer strongest?",
                        ["Many facts with no argument", "A clear argument supported by evidence and a conclusion", "A list of dates", "Only personal opinion"],
                        "B",
                        "A clear argument supported by evidence and a conclusion",
                        "History essays are assessed on argument, evidence and judgement.",
                    ),
                    (
                        "When judging an individual's importance in a depth study, you should:",
                        ["Consider their actions and wider factors", "Ignore other causes", "Only describe their personality", "Use no evidence"],
                        "A",
                        "Consider their actions and wider factors",
                        "A balanced judgement considers both individual actions and broader conditions.",
                    ),
                    (
                        "A depth study is best described as:",
                        ["A broad survey of the whole world", "An in-depth study of a specific society, theme or event", "A list of dates", "An examination of only one source"],
                        "B",
                        "An in-depth study of a specific society, theme or event",
                        "A depth study examines a focused historical subject in detail.",
                    ),
                ],
            ),
        ],
    ),
    _subject(
        "geography-0460",
        "Geography (0460)",
        "0460",
        "Cambridge IGCSE Geography (0460): population and settlement, natural environments, economic development, resource management, and geographical skills and fieldwork.",
        [
            _topic(
                "population-settlement",
                "Population and settlement",
                "Explain population distribution, structure, change, migration, settlement patterns and urban growth.",
                [
                    ("Population", [
                        "Population distribution is uneven and is affected by relief, climate, resources, jobs and transport.",
                        "Population structure is shown by age-sex pyramids, and the dependency ratio compares dependants with the working-age population.",
                        "Migration is movement between places: push factors drive people away and pull factors attract them.",
                    ]),
                    ("Settlements", [
                        "Site factors include water supply, relief, defence, resources and bridging points.",
                        "Settlement patterns are dispersed, nucleated or linear.",
                        "Urbanisation and urban growth bring opportunities and problems such as housing shortages, traffic and pollution.",
                    ]),
                ],
                [
                    "Dependency ratio = (youth + elderly) ÷ working-age population × 100.",
                    "Push factor: a negative condition that drives people away.",
                    "Pull factor: an attraction that draws people to a place.",
                    "Nucleated settlement: buildings clustered together, often around a centre.",
                    "Rural-urban migration is movement from the countryside to towns and cities.",
                ],
                [
                    (
                        "Explain two push factors that cause rural-urban migration. [4]",
                        [
                            "Name a push factor: low farm income or lack of services.",
                            "Explain how it drives people away.",
                            "Name a second push factor such as drought or land shortage.",
                            "Explain the effect: people move to cities for work and services.",
                        ],
                        "Low farm income and lack of services push people from rural areas toward cities for jobs and better services.",
                    ),
                    (
                        "A population pyramid has a wide base and narrow top. What does it suggest?",
                        [
                            "A wide base means a high proportion of young people and a high birth rate.",
                            "A narrow top means relatively few older people and lower life expectancy.",
                            "It suggests a youthful, growing population needing schools and jobs.",
                        ],
                        "A youthful population with a high birth rate and lower life expectancy.",
                    ),
                ],
                [
                    "Use named places or examples where required.",
                    "Always explain why a factor matters, not just state it.",
                    "For urban problems, suggest realistic management strategies.",
                ],
                [
                    "Confusing push and pull factors.",
                    "Saying population pyramids show total population; they show structure.",
                    "Listing urban problems without explaining their causes.",
                ],
                [
                    ("What is the dependency ratio?", "The ratio of non-working dependants to the working-age population."),
                    ("Define push factor.", "A negative condition that drives people away from a place."),
                    ("What does a wide pyramid base show?", "A high proportion of young people."),
                    ("What is a nucleated settlement?", "A settlement where buildings are clustered together."),
                ],
                [
                    (
                        "Which is a push factor for migration?",
                        ["Better-paid jobs in the city", "Lack of schools in rural areas", "Modern hospitals in the city", "Family already living in the city"],
                        "B",
                        "Lack of schools in rural areas",
                        "A lack of services is a negative condition that pushes people away.",
                    ),
                    (
                        "A site with a bridge crossing would be attractive mainly because:",
                        ["It is easy to defend", "It provides a river crossing for transport", "It has rich soil", "It has a dry climate"],
                        "B",
                        "It provides a river crossing for transport",
                        "Bridging points improve movement and trade, attracting settlement.",
                    ),
                    (
                        "Urbanisation is the:",
                        ["Movement of people from cities to villages", "Increase in the proportion of people living in towns and cities", "Decline in total population", "Growth of farms"],
                        "B",
                        "Increase in the proportion of people living in towns and cities",
                        "Urbanisation measures the growing share of the population living in urban areas.",
                    ),
                ],
            ),
            _topic(
                "natural-environments",
                "Natural environments",
                "Study rivers, coasts, weather, climate, ecosystems and the physical processes shaping landscapes.",
                [
                    ("Rivers and coasts", [
                        "Rivers erode by hydraulic action, abrasion, attrition and solution, and transport material by traction, saltation, suspension and solution.",
                        "Upper course features include waterfalls and V-shaped valleys; lower course features include meanders, floodplains and deltas.",
                        "Coastal erosion creates cliffs, caves, arches, stacks and wave-cut platforms; deposition creates beaches, spits and bars.",
                    ]),
                    ("Weather, climate and ecosystems", [
                        "Weather is short-term atmospheric conditions; climate is average weather over about 30 years.",
                        "Rainfall occurs by relief, convection and frontal processes.",
                        "Ecosystems contain producers, consumers and decomposers, and nutrients cycle through food webs; climate and soils affect biomes.",
                    ]),
                ],
                [
                    "Hydraulic action is the force of water against the bed and banks.",
                    "Longshore drift moves sediment along a coast by zig-zag swash and backwash.",
                    "A meander is a bend in a river; an oxbow lake forms when the meander neck is cut through.",
                    "Relief rainfall occurs when moist air is forced up a mountain and cools.",
                    "A food web shows feeding relationships and energy flow between organisms.",
                ],
                [
                    (
                        "Explain how a waterfall forms. [3]",
                        [
                            "Hard rock lies over softer rock, and the river erodes the softer rock faster.",
                            "Undercutting creates a plunge pool and an overhang, which eventually collapses.",
                            "Erosion retreats upstream, forming a gorge.",
                        ],
                        "Erosion undercuts softer rock below a hard cap, creating an overhang that collapses and leaves a waterfall retreating upstream.",
                    ),
                    (
                        "Explain how longshore drift shapes a coastline. [3]",
                        [
                            "Waves approach at an angle, and swash carries sediment up the beach at that angle.",
                            "Backwash returns sediment straight down the beach by gravity.",
                            "Repeated zig-zag movement transports sediment along the coast, building spits.",
                        ],
                        "Angled swash and gravity-driven backwash move sediment in a zig-zag along the coast.",
                    ),
                ],
                [
                    "Name processes and link them to landforms.",
                    "Use labelled sketches if asked to describe landforms.",
                    "For rainfall types, explain the uplift and cooling of moist air.",
                ],
                [
                    "Mixing up weather and climate.",
                    "Confusing erosion and deposition landforms.",
                    "Forgetting that prevailing wind and wave angle drive longshore drift.",
                ],
                [
                    ("What is hydraulic action?", "The force of moving water against the river bed and banks."),
                    ("How does a meander form?", "Erosion on the outer bend and deposition on the inner bend create a curve."),
                    ("What is relief rainfall?", "Moist air is forced upward over hills, cools and condenses."),
                    ("What moves sediment along a coast?", "Longshore drift, caused by angled swash and straight backwash."),
                ],
                [
                    (
                        "Which landform is formed by river deposition?",
                        ["Waterfall", "V-shaped valley", "Delta", "Interlocking spurs"],
                        "C",
                        "Delta",
                        "A delta forms where a river deposits sediment as it enters a slower body of water.",
                    ),
                    (
                        "Which process moves sediment along a beach?",
                        ["Hydraulic action", "Longshore drift", "Attrition", "Corrasion"],
                        "B",
                        "Longshore drift",
                        "Longshore drift moves sediment in a zig-zag pattern along the shore.",
                    ),
                    (
                        "Climate differs from weather because climate:",
                        ["Changes every hour", "Is the average weather over a long period", "Only refers to rainfall", "Measures river flow"],
                        "B",
                        "Is the average weather over a long period",
                        "Climate is the long-term average of weather conditions.",
                    ),
                ],
            ),
            _topic(
                "economic-development",
                "Economic development",
                "Compare levels of development and examine employment, industry, globalisation, inequality and development strategies.",
                [
                    ("Measuring development", [
                        "Development is improvement in living standards, education, health and income; it is measured by GDP per capita, HDI, literacy and life expectancy.",
                        "Countries can be classified as low, middle or high income; the development gap is the difference between them.",
                        "Economic and social indicators together give a fuller picture than income alone.",
                    ]),
                    ("Economic activities and globalisation", [
                        "Employment structure changes with development: primary, secondary, tertiary and quaternary activities.",
                        "Industrial location is influenced by raw materials, transport, labour, energy, markets and government policy.",
                        "Globalisation links economies through trade and investment by multinational companies; it creates jobs but can cause exploitation and environmental damage.",
                    ]),
                ],
                [
                    "The Human Development Index combines income, education and life expectancy.",
                    "Primary industry extracts raw materials from the earth.",
                    "Secondary industry manufactures goods; tertiary industry provides services.",
                    "Quaternary industry involves research and knowledge work.",
                    "The informal sector includes unregistered, small-scale work that is not taxed or regulated.",
                ],
                [
                    (
                        "Explain why a country's employment structure changes as it develops. [4]",
                        [
                            "At low income, most people work in primary activities such as farming and mining.",
                            "As industry grows, manufacturing jobs in the secondary sector increase.",
                            "As incomes rise, services and knowledge jobs expand.",
                            "Mechanisation reduces farm labour and education raises skills.",
                        ],
                        "Development mechanises farming, expands manufacturing and raises demand for services and knowledge work.",
                    ),
                    (
                        "Why can a multinational company benefit a developing country?",
                        [
                            "Identify what a multinational brings: investment, jobs and new technology.",
                            "Explain how local workers gain skills and higher incomes.",
                            "Link this to development through employment and technology transfer.",
                        ],
                        "It creates jobs and transfers skills and technology to the host country.",
                    ),
                ],
                [
                    "Use both economic and social indicators when assessing development.",
                    "Balance advantages and disadvantages of tourism, industry or globalisation.",
                    "Refer to named examples if the question asks for examples.",
                ],
                [
                    "Equating development with a high GDP only.",
                    "Confusing primary and secondary industries.",
                    "Listing globalisation problems without benefits.",
                ],
                [
                    ("What is HDI based on?", "Income, education and life expectancy."),
                    ("What is the tertiary sector?", "Economic activity that provides services."),
                    ("What is a multinational company?", "A company that operates in more than one country."),
                    ("What is the informal sector?", "Small, unregulated work that is not registered or taxed."),
                ],
                [
                    (
                        "Which industry is primary?",
                        ["Car manufacturing", "Fishing", "Banking", "Software design"],
                        "B",
                        "Fishing",
                        "Fishing extracts a natural resource, so it is a primary activity.",
                    ),
                    (
                        "Which measure combines income, education and life expectancy?",
                        ["GDP", "HDI", "GNI per capita only", "Literacy rate only"],
                        "B",
                        "HDI",
                        "The Human Development Index combines income, education and health.",
                    ),
                    (
                        "One disadvantage of globalisation for some countries can be:",
                        ["Spread of technology", "New jobs", "Exploitation of low-paid workers", "Access to new markets"],
                        "C",
                        "Exploitation of low-paid workers",
                        "Multinational companies may seek low labour costs and weak regulations.",
                    ),
                ],
            ),
            _topic(
                "resource-management",
                "Resource management",
                "Evaluate the sustainable management of water, energy and food resources at different scales.",
                [
                    ("Water and food", [
                        "Water supply depends on rainfall, rivers, groundwater and infrastructure; demand comes from households, agriculture and industry.",
                        "Water scarcity is caused by low rainfall, pollution, rising demand and poor management.",
                        "Food demand grows with population and changing diets; intensive farming can cause soil erosion, water pollution and loss of biodiversity.",
                    ]),
                    ("Energy", [
                        "Energy sources are renewable (solar, wind, hydro, tidal, geothermal, biomass) and non-renewable (coal, oil, gas, nuclear).",
                        "Energy supply depends on resource availability, cost, technology, location and policy.",
                        "Sustainable management balances present needs with future generations, conserving resources and reducing pollution.",
                    ]),
                ],
                [
                    "Water scarcity is a shortage of fresh water for human and environmental needs.",
                    "Renewable energy is naturally replenished, such as solar, wind and hydro power.",
                    "Non-renewable energy such as coal, oil and gas will eventually run out.",
                    "Sustainable development meets present needs without preventing future generations from meeting theirs.",
                    "Water conservation includes efficient irrigation, recycling and pricing.",
                ],
                [
                    (
                        "Explain how a water transfer scheme can reduce water scarcity. [3]",
                        [
                            "Describe the scheme: move water from an area of surplus to an area of shortage by pipes or canals.",
                            "Explain the benefit: it supplies homes, farms and industry in the dry area.",
                            "Identify a limitation: cost and ecological impact on source and receiving areas.",
                        ],
                        "It moves water from surplus areas to shortage areas, increasing supply, but it costs money and may harm ecosystems.",
                    ),
                    (
                        "Which is a renewable energy source?",
                        [
                            "Define renewable: naturally replenished in a short time.",
                            "Check each option: coal, oil and gas are fossil fuels.",
                            "Wind is naturally replaced, so it is renewable.",
                        ],
                        "Wind.",
                    ),
                ],
                [
                    "Evaluate sustainability with social, economic and environmental criteria.",
                    "For resource management, name a specific scheme or country if asked.",
                    "Balance advantages and disadvantages.",
                ],
                [
                    "Calling natural gas renewable.",
                    "Ignoring pollution costs of renewable energy equipment.",
                    "Confusing water scarcity with drought only.",
                ],
                [
                    ("What is a renewable energy source?", "An energy source that is naturally replenished, such as wind, solar or hydro power."),
                    ("Define sustainable development.", "Meeting present needs without preventing future generations from meeting theirs."),
                    ("Give one cause of water scarcity.", "Low rainfall, pollution, high demand or poor management."),
                    ("What is a water transfer scheme?", "Moving water from an area of surplus to an area of shortage."),
                ],
                [
                    (
                        "Which energy source is non-renewable?",
                        ["Solar", "Coal", "Tidal", "Geothermal"],
                        "B",
                        "Coal",
                        "Coal is a fossil fuel that takes millions of years to form and will run out.",
                    ),
                    (
                        "Which method best conserves water in farming?",
                        ["Flood irrigation", "Drip irrigation", "Letting water run freely", "Draining wetlands"],
                        "B",
                        "Drip irrigation",
                        "Drip irrigation delivers water directly to plant roots and reduces waste.",
                    ),
                    (
                        "Sustainable resource management mainly aims to:",
                        ["Use all resources now", "Balance present needs with future availability", "Increase pollution", "Ignore environmental costs"],
                        "B",
                        "Balance present needs with future availability",
                        "Sustainability considers the needs of present and future generations.",
                    ),
                ],
            ),
            _topic(
                "geographical-skills",
                "Geographical skills and fieldwork",
                "Interpret maps, graphs, photographs and data; plan fieldwork, present findings and evaluate methods.",
                [
                    ("Map and data skills", [
                        "Maps use grid references, scale, contours and symbols; use four-figure grid references first, then six-figure for precision.",
                        "Relief is shown by contour lines: close contours mean steep land; spot heights give exact elevation.",
                        "Interpret graphs, tables, photographs and satellite images to identify patterns and trends.",
                    ]),
                    ("Fieldwork", [
                        "Fieldwork process: aim or hypothesis, collect data with suitable methods, present results, analyse and evaluate.",
                        "Sampling methods must be representative and safe; use systematic, stratified or random sampling as appropriate.",
                        "Evaluate reliability, accuracy, bias and limitations, and suggest improvements.",
                    ]),
                ],
                [
                    "A six-figure grid reference has three digits for easting followed by three for northing.",
                    "Scale 1:25 000 means 1 cm on the map represents 250 m on the ground.",
                    "Contour lines join points of equal height in metres.",
                    "A hypothesis is a testable statement predicting a relationship.",
                    "A sample survey collects data from a selected subset of the population.",
                ],
                [
                    (
                        "Map scale is 1:50 000. A lake is 4 cm long on the map. Calculate its real length.",
                        [
                            "Scale 1:50 000 means 1 cm = 50,000 cm = 0.5 km.",
                            "Real length = 4 × 0.5 km.",
                            "Real length = 2 km.",
                        ],
                        "2 km",
                    ),
                    (
                        "Contours are closely spaced along a river valley wall. What does this show?",
                        [
                            "Closely spaced contours indicate a steep slope.",
                            "The land rises quickly over a short distance.",
                            "This suggests a steep valley side.",
                        ],
                        "A steep valley side.",
                    ),
                ],
                [
                    "Use the map key, scale and grid references accurately.",
                    "Justify your fieldwork method and sample size.",
                    "Evaluate limitations and suggest realistic improvements.",
                ],
                [
                    "Reading northing before easting in grid references.",
                    "Forgetting to convert scale units.",
                    "Describing results without explaining them.",
                ],
                [
                    ("What do closely spaced contours show?", "A steep slope."),
                    ("How is a six-figure grid reference written?", "Three digits for easting followed by three digits for northing."),
                    ("What is a hypothesis?", "A testable statement predicting a relationship between variables."),
                    ("Why evaluate fieldwork?", "To judge reliability, accuracy and limitations, and suggest improvements."),
                ],
                [
                    (
                        "On a 1:25 000 map, 2 cm represents:",
                        ["50 m", "250 m", "500 m", "2.5 km"],
                        "C",
                        "500 m",
                        "1 cm represents 250 m, so 2 cm represents 500 m.",
                    ),
                    (
                        "A four-figure grid reference gives:",
                        ["Exact location to 10 m", "Location to the nearest 100 m square", "Elevation in metres", "Map scale"],
                        "B",
                        "Location to the nearest 100 m square",
                        "A four-figure grid reference locates a grid square to the nearest 100 m.",
                    ),
                    (
                        "Which is the first step in fieldwork?",
                        ["Presenting data", "Setting an aim or hypothesis", "Evaluating results", "Drawing conclusions"],
                        "B",
                        "Setting an aim or hypothesis",
                        "Fieldwork starts by deciding what you are investigating and predicting an outcome.",
                    ),
                ],
            ),
        ],
    ),
    _subject(
        "economics-0455",
        "Economics (0455)",
        "0455",
        "Cambridge IGCSE Economics (0455): the basic economic problem, demand and supply, market failure, macroeconomic indicators and policies, and international trade and globalisation.",
        [
            _topic(
                "basic-economic-problem",
                "The basic economic problem",
                "Explain scarcity, choice, opportunity cost, factors of production and the role of economic agents.",
                [
                    ("Scarcity and choice", [
                        "The basic economic problem is unlimited wants with limited resources, which forces choices.",
                        "Opportunity cost is the next best alternative given up when a choice is made.",
                        "Factors of production are land, labour, capital and enterprise, with rewards rent, wages, interest and profit.",
                    ]),
                    ("Economic agents and systems", [
                        "Households consume, firms produce, and government regulates and provides public goods; all make choices.",
                        "A production possibility frontier shows combinations of two goods an economy can produce; points inside are inefficient and outside are unattainable.",
                        "Market, planned and mixed economies differ in who owns resources and makes decisions.",
                    ]),
                ],
                [
                    "Scarcity means resources are insufficient to satisfy all wants.",
                    "Opportunity cost is the value of the next best alternative forgone.",
                    "Land earns rent, labour earns wages, capital earns interest and enterprise earns profit.",
                    "A production possibility frontier shows maximum output combinations.",
                    "Capital goods are used to produce other goods; consumer goods satisfy wants directly.",
                ],
                [
                    (
                        "A student has £10 and chooses a cinema ticket instead of a book. What is the opportunity cost?",
                        [
                            "Identify the choice: the cinema ticket.",
                            "Identify the next best alternative given up: the book.",
                            "State the opportunity cost as the book that was not bought.",
                        ],
                        "The book that could have been bought instead.",
                    ),
                    (
                        "Explain why governments provide public goods such as street lighting.",
                        [
                            "Public goods are non-excludable and non-rival, so private firms cannot easily charge users.",
                            "Without government provision, these goods may be underprovided.",
                            "Taxes fund them, benefiting all.",
                        ],
                        "Private markets underprovide public goods because people cannot be charged individually, so government funds them through taxes.",
                    ),
                ],
                [
                    "Always name the next best alternative for opportunity cost.",
                    "Match each factor of production to its reward.",
                    "Use examples to explain scarcity and choice.",
                ],
                [
                    "Defining opportunity cost as money spent rather than the alternative given up.",
                    "Confusing capital with money; capital means man-made resources used to produce goods.",
                    "Saying scarcity affects only poor countries.",
                ],
                [
                    ("What is the basic economic problem?", "Unlimited wants with limited resources, requiring choices."),
                    ("Define opportunity cost.", "The next best alternative given up when making a choice."),
                    ("What is the reward for enterprise?", "Profit."),
                    ("What are the four factors of production?", "Land, labour, capital and enterprise."),
                ],
                [
                    (
                        "Which is an example of opportunity cost?",
                        ["Money spent on a bus fare", "Giving up a part-time job to study", "Total income earned", "A government tax"],
                        "B",
                        "Giving up a part-time job to study",
                        "The income from the job is the next best alternative given up for study time.",
                    ),
                    (
                        "The reward for capital is:",
                        ["Rent", "Wages", "Interest", "Profit"],
                        "C",
                        "Interest",
                        "Capital earns interest as its reward.",
                    ),
                    (
                        "Which factor of production do factory machines represent?",
                        ["Land", "Labour", "Capital", "Enterprise"],
                        "C",
                        "Capital",
                        "Machines are man-made resources used to produce other goods, so they are capital.",
                    ),
                ],
            ),
            _topic(
                "demand-supply-market-equilibrium",
                "Demand, supply and market equilibrium",
                "Analyse demand and supply curves, market equilibrium, shifts, price changes and elasticity.",
                [
                    ("Demand and supply", [
                        "Demand is the quantity consumers are willing and able to buy at each price; the demand curve slopes downward.",
                        "Supply is the quantity producers are willing to sell at each price; the supply curve slopes upward.",
                        "A price change causes movement along a curve; non-price factors such as income, tastes, costs or technology cause a shift.",
                    ]),
                    ("Equilibrium and elasticity", [
                        "Equilibrium is where demand equals supply; a shortage occurs above equilibrium price and a surplus below.",
                        "Price elasticity of demand measures how responsive quantity demanded is to price: PED = % change in quantity ÷ % change in price.",
                        "Goods with many substitutes tend to have elastic demand; necessities with few substitutes tend to have inelastic demand.",
                    ]),
                ],
                [
                    "The demand curve slopes downward and the supply curve slopes upward.",
                    "Equilibrium occurs where quantity demanded equals quantity supplied.",
                    "PED = % change in quantity demanded ÷ % change in price.",
                    "A rightward shift in demand raises equilibrium price and quantity.",
                    "A rightward shift in supply lowers equilibrium price and raises quantity.",
                ],
                [
                    (
                        "Market demand is 200 units and supply is 150 units at £10. What happens?",
                        [
                            "Quantity demanded exceeds quantity supplied, creating a shortage of 50 units.",
                            "Price rises as buyers compete.",
                            "Higher price reduces demand and increases supply until equilibrium.",
                        ],
                        "A shortage of 50 units causes price to rise toward equilibrium.",
                    ),
                    (
                        "Calculate PED when price rises 10% and quantity demanded falls 20%.",
                        [
                            "Use PED = % change in quantity demanded ÷ % change in price.",
                            "PED = (-20) ÷ (+10) = -2.",
                            "Since the absolute value is greater than 1, demand is elastic.",
                        ],
                        "−2 (elastic demand)",
                    ),
                ],
                [
                    "Always label price on the vertical axis and quantity on the horizontal axis.",
                    "Distinguish shifts of a curve from movements along it.",
                    "Show shortages and surpluses clearly on diagrams.",
                ],
                [
                    "Shifting the curve when price changes; that is a movement along the curve.",
                    "Confusing a change in demand with a change in quantity demanded.",
                    "Ignoring the sign or magnitude in PED.",
                ],
                [
                    ("What causes a movement along a demand curve?", "A change in the good's own price."),
                    ("What is market equilibrium?", "The price where quantity demanded equals quantity supplied."),
                    ("What does elastic demand mean?", "Quantity demanded responds proportionately more than price."),
                    ("What happens when supply increases?", "Equilibrium price falls and quantity rises."),
                ],
                [
                    (
                        "Which factor shifts the demand curve for coffee to the right?",
                        ["A fall in the price of coffee", "A rise in consumer income", "A rise in coffee production costs", "A fall in the number of buyers"],
                        "B",
                        "A rise in consumer income",
                        "Higher income increases demand at every price, shifting demand right.",
                    ),
                    (
                        "If price is above equilibrium, the market has:",
                        ["A shortage", "Equilibrium", "A surplus", "No supply"],
                        "C",
                        "A surplus",
                        "At a price above equilibrium, quantity supplied exceeds quantity demanded.",
                    ),
                    (
                        "PED = -0.5 means demand is:",
                        ["Elastic", "Inelastic", "Unit elastic", "Perfectly elastic"],
                        "B",
                        "Inelastic",
                        "The absolute value is less than 1, so quantity demanded responds less than proportionately to price.",
                    ),
                ],
            ),
            _topic(
                "market-failure-government",
                "Market failure and government intervention",
                "Explain externalities, public goods and information gaps, and evaluate taxes, subsidies, regulation and other policies.",
                [
                    ("Market failure", [
                        "Market failure occurs when the free market produces an inefficient allocation of resources.",
                        "Negative externalities are costs imposed on third parties, such as pollution; positive externalities are benefits to third parties, such as education.",
                        "Public goods are non-rival and non-excludable, so markets underprovide them; merit goods are underconsumed and demerit goods overconsumed.",
                    ]),
                    ("Government intervention", [
                        "Taxes raise costs and reduce consumption of demerit goods; subsidies lower costs and encourage merit goods.",
                        "Regulation sets standards, information helps consumers decide, and state provision supplies public goods.",
                        "Policies have limitations: cost, unintended consequences, imperfect information and market distortion.",
                    ]),
                ],
                [
                    "Private cost is paid by the producer or consumer; external cost is paid by third parties.",
                    "Social cost = private cost + external cost.",
                    "Public goods are non-excludable and non-rival.",
                    "A subsidy is a government payment that lowers production costs or price.",
                    "An indirect tax raises the cost of a good, often to reduce consumption.",
                ],
                [
                    (
                        "Explain how a tax on sugary drinks can reduce market failure. [4]",
                        [
                            "Identify the failure: overconsumption of a demerit good causes health costs to society.",
                            "Explain the policy: a tax raises price and reduces quantity demanded.",
                            "Benefit: less consumption and lower external health costs.",
                            "Limitation: it may burden lower-income households and consumers may switch to substitutes.",
                        ],
                        "A tax raises the price of sugary drinks, reducing consumption and related health costs, though it may burden poorer households and lead to substitution.",
                    ),
                    (
                        "Why are street lights an example of a public good?",
                        [
                            "They are non-excludable: people cannot easily be stopped from using the light.",
                            "They are non-rival: one person's use does not reduce availability to others.",
                            "Private firms cannot charge easily, so government provides them.",
                        ],
                        "They are non-excludable and non-rival, so the market would underprovide them.",
                    ),
                ],
                [
                    "Use private, external and social cost to analyse externalities.",
                    "Evaluate government policies with costs and limitations.",
                    "Give examples of merit, demerit and public goods.",
                ],
                [
                    "Saying all government intervention works perfectly.",
                    "Confusing merit goods with public goods.",
                    "Forgetting third-party effects in externalities.",
                ],
                [
                    ("What is a negative externality?", "A cost imposed on a third party by an economic activity."),
                    ("What are the two features of a public good?", "Non-excludable and non-rival."),
                    ("What is a subsidy?", "A government payment to reduce production costs or lower prices."),
                    ("Why do markets underprovide public goods?", "People cannot be excluded or charged individually, so firms cannot profit from providing them."),
                ],
                [
                    (
                        "Pollution from a factory is an example of:",
                        ["Private cost", "Negative externality", "Positive externality", "Subsidy"],
                        "B",
                        "Negative externality",
                        "Pollution imposes a cost on third parties, which is a negative externality.",
                    ),
                    (
                        "Which policy best reduces consumption of a demerit good?",
                        ["A subsidy", "An indirect tax", "Lower regulation", "More advertising"],
                        "B",
                        "An indirect tax",
                        "A tax raises the price and discourages consumption of a demerit good.",
                    ),
                    (
                        "A merit good is likely to be:",
                        ["Overconsumed in a free market", "Underconsumed in a free market", "Always a public good", "Always non-excludable"],
                        "B",
                        "Underconsumed in a free market",
                        "Consumers may underestimate the private and social benefits of merit goods such as education.",
                    ),
                ],
            ),
            _topic(
                "macroeconomic-aims-indicators",
                "Macroeconomic aims and indicators",
                "Explain economic growth, inflation, unemployment and balance of payments, including how they are measured.",
                [
                    ("Macroeconomic aims", [
                        "Main aims include economic growth, low inflation, low unemployment, balance of payments stability and fair income distribution.",
                        "Economic growth is an increase in real GDP; nominal GDP must be adjusted for inflation to measure real growth.",
                        "Inflation is a sustained rise in the general price level and is measured using the consumer price index.",
                    ]),
                    ("Measuring performance", [
                        "Unemployment counts people willing and able to work who cannot find jobs; types include cyclical, structural, frictional and seasonal.",
                        "The balance of payments records a country's transactions with the rest of the world; the current account covers trade in goods and services.",
                        "Indicators have limitations: GDP ignores income distribution, unpaid work and environmental costs.",
                    ]),
                ],
                [
                    "GDP is the total value of final goods and services produced in a country.",
                    "Real GDP is nominal GDP adjusted for inflation.",
                    "Inflation rate is the percentage change in the consumer price index over time.",
                    "Unemployment rate = unemployed ÷ labour force × 100.",
                    "The current account records trade in goods and services plus incomes and transfers with other countries.",
                ],
                [
                    (
                        "A country's nominal GDP rises 6% while inflation is 4%. What is the real growth?",
                        [
                            "Real growth is approximately nominal growth minus inflation.",
                            "6% − 4% = 2%.",
                            "Real output grew by about 2%.",
                        ],
                        "About 2%",
                    ),
                    (
                        "Explain one limitation of using GDP per capita to compare living standards.",
                        [
                            "GDP per capita averages income but hides inequality.",
                            "It excludes unpaid work and environmental damage.",
                            "It does not show health, education or leisure.",
                        ],
                        "It hides income inequality and ignores unpaid work, environmental costs and well-being.",
                    ),
                ],
                [
                    "Know definitions and formulas for each indicator.",
                    "Evaluate any indicator: state what it includes and what it misses.",
                    "Distinguish nominal and real values when inflation is mentioned.",
                ],
                [
                    "Confusing nominal and real GDP.",
                    "Saying GDP measures happiness or well-being.",
                    "Treating all unemployment as the same type.",
                ],
                [
                    ("What is inflation?", "A sustained rise in the general price level over time."),
                    ("What is real GDP?", "GDP adjusted for inflation, measuring the real change in output."),
                    ("Formula for the unemployment rate?", "Unemployed ÷ labour force × 100."),
                    ("What does the current account record?", "Trade in goods and services plus income and transfers with other countries."),
                ],
                [
                    (
                        "Nominal GDP rises by 5% and inflation is 2%. Real GDP grows by about:",
                        ["7%", "5%", "3%", "2%"],
                        "C",
                        "3%",
                        "Real growth is approximately 5% − 2% = 3%.",
                    ),
                    (
                        "Which type of unemployment is caused by a recession and falling demand?",
                        ["Structural", "Cyclical", "Frictional", "Seasonal"],
                        "B",
                        "Cyclical",
                        "Cyclical unemployment rises during downturns when demand for goods and labour falls.",
                    ),
                    (
                        "A limitation of GDP as a welfare measure is that it:",
                        ["Includes all leisure time", "Ignores income distribution and environmental costs", "Measures prices accurately", "Counts unpaid work"],
                        "B",
                        "Ignores income distribution and environmental costs",
                        "GDP measures output but not how income is shared or the environmental damage caused.",
                    ),
                ],
            ),
            _topic(
                "macroeconomic-policies",
                "Macroeconomic policies",
                "Compare fiscal, monetary and supply-side policies and assess their likely effects and limitations.",
                [
                    ("Fiscal policy", [
                        "Fiscal policy uses government spending and taxation to influence the economy.",
                        "Expansionary fiscal policy raises spending or cuts taxes to boost demand; contractionary policy reduces demand to control inflation.",
                        "A budget deficit occurs when spending exceeds tax revenue; a surplus occurs when revenue exceeds spending.",
                    ]),
                    ("Monetary and supply-side policy", [
                        "Monetary policy uses interest rates, money supply and the exchange rate; lower interest rates encourage borrowing and spending.",
                        "Supply-side policies increase productive capacity through education, training, infrastructure and deregulation.",
                        "Policies conflict: reducing inflation may raise unemployment, and faster growth may worsen the current account.",
                    ]),
                ],
                [
                    "Fiscal policy is government spending and taxation.",
                    "Monetary policy is central bank control of interest rates and money supply.",
                    "Lower interest rates reduce saving and borrowing costs, raising demand.",
                    "Supply-side policy shifts aggregate supply right by improving productivity.",
                    "Conflict of aims: lower inflation versus lower unemployment.",
                ],
                [
                    (
                        "Explain how raising income tax could reduce inflation. [3]",
                        [
                            "Higher tax reduces households' disposable income.",
                            "Consumption falls, reducing aggregate demand.",
                            "Lower demand pressure slows price rises, reducing demand-pull inflation.",
                        ],
                        "Higher tax cuts disposable income and consumption, lowering demand-pull pressure on prices.",
                    ),
                    (
                        "Which policy is supply-side?",
                        [
                            "Define supply-side policy: it increases productive capacity.",
                            "Check each option: interest rates and tax cuts affect demand.",
                            "Training improves workers' skills and productive capacity, so it is supply-side.",
                        ],
                        "Increasing government spending on training.",
                    ),
                ],
                [
                    "Match the policy to the problem: inflation, unemployment, growth or trade.",
                    "Discuss advantages and disadvantages before judging.",
                    "Use real-world examples where possible.",
                ],
                [
                    "Confusing fiscal and monetary policy.",
                    "Thinking lower interest rates always reduce inflation.",
                    "Forgetting time lags and conflicts between aims.",
                ],
                [
                    ("What is fiscal policy?", "The use of government spending and taxation to influence the economy."),
                    ("What is monetary policy?", "Central bank policy using interest rates and the money supply."),
                    ("What is a budget deficit?", "Government spending exceeds tax revenue."),
                    ("What is a supply-side policy?", "A policy that increases the economy's productive capacity."),
                ],
                [
                    (
                        "Which is an example of monetary policy?",
                        ["Increasing government spending", "Raising interest rates", "Building a new motorway", "Raising income tax"],
                        "B",
                        "Raising interest rates",
                        "Interest rates are controlled by the central bank under monetary policy.",
                    ),
                    (
                        "A government reduces spending and raises taxes to slow inflation. This is:",
                        ["Expansionary fiscal policy", "Contractionary fiscal policy", "Expansionary monetary policy", "Supply-side policy"],
                        "B",
                        "Contractionary fiscal policy",
                        "Cutting spending and raising taxes reduces aggregate demand.",
                    ),
                    (
                        "Investment in education and training is mainly:",
                        ["Fiscal demand policy", "Supply-side policy", "Monetary policy", "Trade policy"],
                        "B",
                        "Supply-side policy",
                        "Education and training improve productivity and productive capacity.",
                    ),
                ],
            ),
            _topic(
                "international-trade-globalisation",
                "International trade and globalisation",
                "Explain specialisation, exchange rates, trade barriers, protectionism and the effects of global interdependence.",
                [
                    ("Trade and specialisation", [
                        "International trade allows countries to specialise in goods they produce efficiently and trade for others.",
                        "Absolute advantage means producing more with the same resources; comparative advantage means producing at lower opportunity cost.",
                        "Free trade removes barriers; protectionism uses tariffs, quotas, subsidies and embargoes.",
                    ]),
                    ("Exchange rates and globalisation", [
                        "Appreciation raises a currency's value, making exports dearer and imports cheaper; depreciation does the opposite.",
                        "Multinational companies invest across borders, creating jobs, technology transfer and trade, but may exploit labour or harm the environment.",
                        "Globalisation increases interdependence: advantages include wider choice and lower prices; disadvantages include inequality and vulnerability to global shocks.",
                    ]),
                ],
                [
                    "A tariff is a tax on imported goods.",
                    "A quota is a limit on the quantity imported.",
                    "Appreciation is a rise in the value of a currency.",
                    "Comparative advantage is producing at lower opportunity cost than another country.",
                    "Protectionism is policies that restrict imports to protect domestic producers.",
                ],
                [
                    (
                        "Explain one advantage and one disadvantage of a tariff on steel imports. [4]",
                        [
                            "Advantage: it protects domestic steel producers and jobs from cheaper imports.",
                            "Disadvantage: it raises costs for industries that use steel and may cause retaliation.",
                            "Consumers pay higher prices and efficiency may fall.",
                            "Draw a judgement about the overall effect.",
                        ],
                        "A tariff protects domestic steel jobs but raises input costs and consumer prices and risks trade retaliation.",
                    ),
                    (
                        "If a currency appreciates, what happens to exports and imports?",
                        [
                            "Appreciation makes exports more expensive for foreign buyers, so exports may fall.",
                            "Imports become cheaper for domestic buyers, so imports may rise.",
                        ],
                        "Exports become dearer and may fall; imports become cheaper and may rise.",
                    ),
                ],
                [
                    "Balance advantages and disadvantages of trade and protectionism.",
                    "For exchange-rate questions, state the effect on export and import prices.",
                    "Use examples of countries or trading blocs where possible.",
                ],
                [
                    "Saying tariffs are paid by exporters; importers and consumers pay them.",
                    "Confusing appreciation with depreciation.",
                    "Assuming free trade benefits everyone equally.",
                ],
                [
                    ("What is a tariff?", "A tax on imported goods."),
                    ("What is a quota?", "A limit on the quantity of a good that can be imported."),
                    ("What does currency appreciation do to exports?", "Makes them more expensive abroad, so quantity exported may fall."),
                    ("What is comparative advantage?", "Producing a good at a lower opportunity cost than another country."),
                ],
                [
                    (
                        "Which policy restricts imports by limiting quantity?",
                        ["Tariff", "Quota", "Subsidy", "Devaluation"],
                        "B",
                        "Quota",
                        "A quota sets a maximum quantity of a good that may be imported.",
                    ),
                    (
                        "One advantage of free trade is:",
                        ["Higher consumer choice and lower prices", "Protected domestic jobs", "No risk of global shocks", "Higher tax revenue from tariffs"],
                        "A",
                        "Higher consumer choice and lower prices",
                        "Free trade increases competition and gives consumers more choice at lower prices.",
                    ),
                    (
                        "When a currency depreciates, exports become:",
                        ["More expensive abroad", "Cheaper abroad", "Unchanged abroad", "Illegal abroad"],
                        "B",
                        "Cheaper abroad",
                        "A weaker currency makes exports cheaper for foreign buyers, which can raise export demand.",
                    ),
                ],
            ),
        ],
    ),
    _subject(
        "computer-science-0478",
        "Computer Science (0478)",
        "0478",
        "Cambridge IGCSE Computer Science (0478): data representation, data transmission, hardware and software, networks and cybersecurity, algorithms and programming, databases, and Boolean logic.",
        [
            _topic(
                "data-representation",
                "Data representation",
                "Convert between number systems and explain binary arithmetic, text, images, sound and data storage.",
                [
                    ("Number systems", [
                        "Binary uses base 2 digits 0 and 1; denary uses base 10; hexadecimal uses base 16 with digits 0-9 and A-F.",
                        "Convert binary to denary using place values 128, 64, 32, 16, 8, 4, 2, 1; convert to hexadecimal by grouping bits into nibbles.",
                        "Binary addition rules: 0+0=0, 1+0=1, 1+1=10 (carry 1) and 1+1+1=11.",
                    ]),
                    ("Representing data", [
                        "Characters use character sets such as ASCII and Unicode; Unicode supports more characters and languages.",
                        "Images are stored as pixels; resolution and colour depth affect file size and quality.",
                        "Sound is sampled; sample rate and bit depth affect quality and size, and compression can be lossy or lossless.",
                    ]),
                ],
                [
                    "1 byte = 8 bits; 1 KiB = 1024 bytes and 1 MiB = 1024 KiB.",
                    "Hexadecimal is shorthand for binary because each hex digit represents 4 bits.",
                    "A logical shift left multiplies by 2; a logical shift right divides by 2.",
                    "Image file size in bits ≈ width × height × colour depth.",
                    "Lossy compression permanently removes data; lossless compression allows exact reconstruction.",
                ],
                [
                    (
                        "Convert binary 1011 0110 to denary and hexadecimal.",
                        [
                            "Denary: 128 + 32 + 16 + 4 + 2 = 182.",
                            "Group the bits into nibbles: 1011 = B and 0110 = 6.",
                            "Hexadecimal value = B6.",
                        ],
                        "Denary 182; hexadecimal B6",
                    ),
                    (
                        "An image is 100 × 200 pixels with an 8-bit colour depth. Calculate its file size in bytes.",
                        [
                            "File size in bits = 100 × 200 × 8.",
                            "File size = 160,000 bits.",
                            "Divide by 8: 20,000 bytes.",
                        ],
                        "20,000 bytes",
                    ),
                ],
                [
                    "Learn binary place values and hexadecimal digits A-F.",
                    "Show working for binary addition and number conversions.",
                    "State whether compression is lossy or lossless and give one effect.",
                ],
                [
                    "Mixing up bits and bytes; 1 byte equals 8 bits.",
                    "Forgetting the carry in binary addition.",
                    "Thinking lossy compression can restore the original file exactly.",
                ],
                [
                    ("How many bits are in a nibble?", "4 bits, equal to one hexadecimal digit."),
                    ("Convert 1111 to denary.", "15."),
                    ("What is colour depth?", "The number of bits used to store the colour of each pixel."),
                    ("Lossy versus lossless compression?", "Lossy permanently removes data; lossless allows exact reconstruction."),
                ],
                [
                    (
                        "What is binary 0101 in denary?",
                        ["4", "5", "6", "10"],
                        "B",
                        "5",
                        "0101 = 4 + 1 = 5 in denary.",
                    ),
                    (
                        "Which file size is largest?",
                        ["1 KB", "1 MB", "1 GB", "1 byte"],
                        "C",
                        "1 GB",
                        "A gigabyte is larger than a megabyte, kilobyte or byte.",
                    ),
                    (
                        "Sampling an analogue sound at a higher sample rate generally:",
                        ["Reduces file size", "Increases accuracy and file size", "Has no effect", "Removes all noise"],
                        "B",
                        "Increases accuracy and file size",
                        "More samples per second capture the waveform more accurately but use more storage.",
                    ),
                ],
            ),
            _topic(
                "data-transmission",
                "Data transmission",
                "Explain packets, protocols, error detection, encryption and methods of data transmission.",
                [
                    ("Packets and protocols", [
                        "Data is broken into packets containing a header with source, destination and sequence, a payload and an error-check trailer.",
                        "Packet switching routes packets independently and reassembles them at the destination; packets may arrive out of order.",
                        "Protocols are agreed rules for communication, such as TCP/IP, HTTP/HTTPS, FTP, SMTP, POP3 and IMAP.",
                    ]),
                    ("Transmission, errors and security", [
                        "Transmission can be wired, using copper or fibre optic cable, or wireless, using Wi-Fi, Bluetooth or cellular networks.",
                        "Error detection uses parity, checksums, echo checks or automatic repeat request; check digits detect input errors.",
                        "Encryption scrambles data using a key; symmetric encryption uses one key and asymmetric uses a public and private key pair.",
                    ]),
                ],
                [
                    "A packet has a header, a payload and a trailer for error checking.",
                    "Packet switching allows packets to use different routes and be reassembled in order.",
                    "A parity check adds a bit so the number of 1 bits is even or odd.",
                    "Fibre optic cable transmits data as pulses of light and is immune to electrical interference.",
                    "Symmetric encryption uses the same key to encrypt and decrypt; asymmetric uses a key pair.",
                ],
                [
                    (
                        "Explain how a parity check detects an error.",
                        [
                            "A parity bit is added so the total number of 1 bits is even or odd.",
                            "The receiver counts the 1 bits in the received byte.",
                            "If the count does not match the agreed parity, an error is detected.",
                        ],
                        "The receiver checks whether the number of 1 bits still matches the agreed parity; if not, an error occurred.",
                    ),
                    (
                        "Why is packet switching efficient?",
                        [
                            "The network can route packets along different available paths.",
                            "Links are shared, and only damaged packets need to be resent.",
                            "Packets are reassembled in the correct order at the destination.",
                        ],
                        "It shares network links efficiently and can resend only damaged packets.",
                    ),
                ],
                [
                    "Name the protocol and its purpose in exam answers.",
                    "Distinguish error detection from error correction.",
                    "Compare wired and wireless transmission on speed, security and interference.",
                ],
                [
                    "Saying packets always arrive in order; they can arrive out of order.",
                    "Confusing encryption with compression.",
                    "Thinking a parity check can correct errors.",
                ],
                [
                    ("What are the three parts of a packet?", "Header, payload and trailer for error checking."),
                    ("What is a protocol?", "An agreed set of rules for communication between devices."),
                    ("What is the purpose of a checksum?", "To detect whether data has been corrupted during transmission."),
                    ("Difference between symmetric and asymmetric encryption?", "Symmetric uses one shared key; asymmetric uses a public and private key pair."),
                ],
                [
                    (
                        "Which protocol is used to send email from a client to a server?",
                        ["HTTP", "SMTP", "FTP", "TCP"],
                        "B",
                        "SMTP",
                        "SMTP is the protocol for sending and transferring email.",
                    ),
                    (
                        "A parity check can:",
                        ["Correct any error automatically", "Detect some transmission errors", "Encrypt data", "Compress data"],
                        "B",
                        "Detect some transmission errors",
                        "A parity check detects some errors but cannot correct them.",
                    ),
                    (
                        "Which transmission medium uses pulses of light?",
                        ["Copper cable", "Fibre optic cable", "Wi-Fi", "Bluetooth"],
                        "B",
                        "Fibre optic cable",
                        "Fibre optic cables transmit data as pulses of light.",
                    ),
                ],
            ),
            _topic(
                "hardware-software",
                "Hardware and software",
                "Describe computer architecture, processors, memory, storage, operating systems and types of software.",
                [
                    ("Computer architecture", [
                        "The CPU fetches, decodes and executes instructions using the control unit, arithmetic logic unit and registers.",
                        "The fetch-decode-execute cycle uses the program counter, memory address register, memory data register and accumulator.",
                        "Von Neumann architecture stores instructions and data in the same main memory.",
                    ]),
                    ("Memory, storage and software", [
                        "RAM is volatile and holds current programs and data; ROM is non-volatile and stores boot instructions.",
                        "Secondary storage is non-volatile: magnetic hard disks, optical discs and solid-state drives; cloud storage is remote.",
                        "System software includes the operating system and utilities; application software performs user tasks; compilers translate high-level code to machine code.",
                    ]),
                ],
                [
                    "CPU components include the control unit, ALU, registers and cache.",
                    "Fetch-decode-execute cycle: fetch the instruction, decode it and execute it.",
                    "RAM is volatile; ROM is non-volatile.",
                    "Clock speed in GHz, number of cores and cache size affect CPU performance.",
                    "A compiler translates source code into machine code; an interpreter translates and executes line by line.",
                ],
                [
                    (
                        "Explain the role of the ALU in the CPU.",
                        [
                            "ALU stands for arithmetic logic unit.",
                            "It performs arithmetic calculations such as addition and subtraction.",
                            "It performs logical operations such as comparisons and AND/OR.",
                        ],
                        "The ALU carries out arithmetic and logical operations on data.",
                    ),
                    (
                        "State two differences between RAM and ROM.",
                        [
                            "RAM is volatile and loses data when power is off; ROM is non-volatile.",
                            "RAM can be read and written; ROM is mainly read-only.",
                            "RAM stores current programs; ROM stores boot instructions.",
                        ],
                        "RAM is volatile and writable; ROM is non-volatile and mainly read-only.",
                    ),
                ],
                [
                    "Use correct register names in fetch-decode-execute questions.",
                    "Compare storage types on capacity, speed, cost and portability.",
                    "Explain why a characteristic improves performance, such as more cores allowing parallel processing.",
                ],
                [
                    "Saying ROM can be easily changed by the user.",
                    "Confusing RAM with secondary storage.",
                    "Mixing up compilers and interpreters.",
                ],
                [
                    ("What is the fetch-decode-execute cycle?", "The CPU fetches an instruction, decodes it and executes it."),
                    ("What does RAM stand for and is it volatile?", "Random Access Memory; yes, it is volatile."),
                    ("What is an SSD?", "Solid-state secondary storage with no moving parts, fast and durable."),
                    ("Compiler versus interpreter?", "A compiler translates all code to machine code before running; an interpreter translates and runs line by line."),
                ],
                [
                    (
                        "Which CPU component carries out calculations?",
                        ["Control unit", "ALU", "Program counter", "RAM"],
                        "B",
                        "ALU",
                        "The arithmetic logic unit performs calculations and logical comparisons.",
                    ),
                    (
                        "Which memory loses its contents when power is switched off?",
                        ["ROM", "RAM", "SSD", "Optical disc"],
                        "B",
                        "RAM",
                        "RAM is volatile and loses its contents without power.",
                    ),
                    (
                        "Which type of software is an operating system?",
                        ["Application software", "System software", "Utility only", "Firmware only"],
                        "B",
                        "System software",
                        "An operating system manages hardware and provides services, so it is system software.",
                    ),
                ],
            ),
            _topic(
                "networks-cybersecurity",
                "Networks and cybersecurity",
                "Explain network types, topologies, threats, vulnerabilities and appropriate security measures.",
                [
                    ("Networks", [
                        "A LAN covers a small area such as a school; a WAN covers a large geographical area, such as the internet.",
                        "Topologies include star with a central switch, bus and mesh with multiple redundant paths.",
                        "Network hardware includes routers, switches, hubs, wireless access points, modems and network interface cards; devices have a MAC address and an IP address.",
                    ]),
                    ("Cybersecurity", [
                        "Threats include malware such as viruses, worms and Trojans, phishing, pharming, brute-force attacks, denial of service and social engineering.",
                        "Protection includes strong passwords, two-factor authentication, encryption, firewalls, anti-malware software and regular updates.",
                        "Users should back up data, avoid unknown links and limit what they share online.",
                    ]),
                ],
                [
                    "LAN means local area network covering a small area; WAN means wide area network covering a large area.",
                    "A router connects networks and routes packets; a switch connects devices within a LAN.",
                    "A MAC address is a unique hardware identifier; an IP address identifies a device on a network.",
                    "Phishing tricks users into revealing personal details through fake messages or websites.",
                    "A firewall filters incoming and outgoing network traffic.",
                ],
                [
                    (
                        "Explain why a star topology is often used in a school network.",
                        [
                            "All devices connect to a central switch.",
                            "If one cable fails, only that device is affected.",
                            "It is easy to add devices and manage the network centrally.",
                        ],
                        "A central switch makes management easy and limits the effect of a single cable failure.",
                    ),
                    (
                        "Identify one way to reduce the risk of phishing.",
                        [
                            "Do not click links in unexpected emails; verify the sender.",
                            "Check website addresses carefully for spelling and HTTPS.",
                            "Use two-factor authentication and report suspicious messages.",
                        ],
                        "Verify the sender and avoid clicking unexpected links or entering details on unfamiliar sites.",
                    ),
                ],
                [
                    "Match each threat to a suitable countermeasure.",
                    "Explain how a protection works, not just name it.",
                    "Use correct network terms such as router, switch, IP and MAC.",
                ],
                [
                    "Saying a switch routes data between different networks; that is a router.",
                    "Confusing malware types: a worm spreads by itself, while a Trojan disguises itself.",
                    "Thinking antivirus alone prevents all attacks.",
                ],
                [
                    ("What does a router do?", "Connects different networks and forwards data packets between them."),
                    ("What is phishing?", "A fraudulent attempt to obtain sensitive information by disguising as a trusted entity."),
                    ("What is a MAC address?", "A unique hardware address assigned to a network interface."),
                    ("What is a firewall?", "Software or hardware that filters network traffic to block unwanted access."),
                ],
                [
                    (
                        "Which device forwards packets between different networks?",
                        ["Switch", "Router", "Hub", "Access point"],
                        "B",
                        "Router",
                        "Routers connect networks and forward packets between them.",
                    ),
                    (
                        "Which is a social engineering attack?",
                        ["Denial of service", "Phishing email", "SQL injection", "Brute force"],
                        "B",
                        "Phishing email",
                        "Phishing manipulates people into revealing information rather than attacking technology directly.",
                    ),
                    (
                        "Which address is unique to a network interface and fixed by the manufacturer?",
                        ["IP address", "MAC address", "URL", "Port number"],
                        "B",
                        "MAC address",
                        "A MAC address is a unique hardware identifier assigned to a network interface.",
                    ),
                ],
            ),
            _topic(
                "algorithms-programming",
                "Algorithms and programming",
                "Design and trace algorithms using pseudocode, flowcharts, selection, iteration, arrays and subprograms.",
                [
                    ("Designing algorithms", [
                        "An algorithm is a sequence of clear steps that solves a problem; it can be shown as pseudocode or a flowchart.",
                        "Flowchart symbols: oval for start/end, parallelogram for input/output, rectangle for process and diamond for decision.",
                        "Use sequence, selection (IF/CASE) and iteration (count-controlled and condition-controlled loops).",
                    ]),
                    ("Programming constructs", [
                        "Variables store values that can change; constants stay fixed; meaningful identifiers improve readability.",
                        "Arrays store multiple values of the same data type under one name and are accessed by index.",
                        "Subprograms are procedures that do not return a value and functions that return a value; parameters pass data in and arguments are the actual values.",
                        "Validation checks input, e.g. range check, type check, length check and presence check; verification checks data was copied correctly.",
                    ]),
                ],
                [
                    "Iteration repeats instructions; count-controlled loops repeat a set number of times.",
                    "A condition-controlled loop repeats until or while a condition is true.",
                    "An array index usually starts at 0 in many languages; check the exam pseudocode convention.",
                    "A function returns a value; a procedure does not.",
                    "A syntax error breaks the rules of the language; a logic error produces the wrong result.",
                ],
                [
                    (
                        "Write pseudocode to add the numbers 1 to 10 and output the total.",
                        [
                            "Set total = 0.",
                            "Use a count-controlled loop FOR i = 1 TO 10.",
                            "Add i to total each time, then output total after the loop.",
                        ],
                        "total ← 0; FOR i ← 1 TO 10 DO total ← total + i ENDFOR; OUTPUT total",
                    ),
                    (
                        "Trace the algorithm: set x = 3; while x < 12: output x; x = x + 3.",
                        [
                            "Start x = 3; 3 < 12 is true, so output 3 and set x = 6.",
                            "Output 6 and set x = 9; output 9 and set x = 12.",
                            "12 < 12 is false, so the loop stops. Output: 3, 6, 9.",
                        ],
                        "3, 6, 9",
                    ),
                ],
                [
                    "Trace algorithms with a table showing variable values at each step.",
                    "Check loop conditions carefully: 'while' tests before the loop body, 'repeat' tests after.",
                    "Use meaningful variable names and indent loops clearly.",
                ],
                [
                    "Using the wrong loop condition, causing one extra or one missing repetition.",
                    "Confusing a function with a procedure.",
                    "Forgetting to initialise a total or counter before a loop.",
                ],
                [
                    ("What is an algorithm?", "A sequence of clear steps that solves a problem."),
                    ("Flowchart symbol for a decision?", "A diamond."),
                    ("Difference between a function and a procedure?", "A function returns a value; a procedure does not."),
                    ("What is a logic error?", "An error where the program runs but produces an incorrect result."),
                ],
                [
                    (
                        "Which loop is count-controlled?",
                        ["WHILE x < 10", "REPEAT ... UNTIL x = 10", "FOR i = 1 TO 5", "IF x = 1 THEN"],
                        "C",
                        "FOR i = 1 TO 5",
                        "A FOR loop repeats a set number of times, so it is count-controlled.",
                    ),
                    (
                        "What is the output of: x = 2; FOR i = 1 TO 3: x = x * 2?",
                        ["6", "8", "16", "4"],
                        "C",
                        "16",
                        "Starting at 2: after 3 doublings, x = 2 × 2 × 2 × 2 = 16.",
                    ),
                    (
                        "A validation check that ensures a value is between 1 and 100 is a:",
                        ["Type check", "Range check", "Length check", "Presence check"],
                        "B",
                        "Range check",
                        "A range check tests whether a value falls between specified limits.",
                    ),
                ],
            ),
            _topic(
                "databases",
                "Databases",
                "Explain relational database structures, keys, validation, verification and query concepts.",
                [
                    ("Relational databases", [
                        "A table stores records (rows) made of fields (columns); each field has a data type such as text, number, date or Boolean.",
                        "A primary key uniquely identifies each record; a foreign key is a primary key from another table used to link tables.",
                        "Relationships link tables: one-to-one, one-to-many or many-to-many; many-to-many needs a link table.",
                        "Normalisation reduces duplication and errors by splitting data into related tables.",
                    ]),
                    ("Queries and data integrity", [
                        "SQL SELECT retrieves data: SELECT fields FROM table WHERE condition ORDER BY field.",
                        "Validation checks input against rules: range, type, length, presence, format and check digit.",
                        "Verification confirms data was entered or copied correctly: double entry or visual checking.",
                    ]),
                ],
                [
                    "Primary key: a field that uniquely identifies each record.",
                    "Foreign key: a field that refers to the primary key of another table.",
                    "One-to-many: one record in table A links to many records in table B.",
                    "SELECT * FROM Students WHERE Year = 11; retrieves matching records.",
                    "A database management system (DBMS) controls access, security and backup of a database.",
                ],
                [
                    (
                        "Explain why a primary key is needed in a table of students.",
                        [
                            "Students may share the same name.",
                            "A primary key such as student ID uniquely identifies each record.",
                            "It prevents duplicate records and allows reliable linking to other tables.",
                        ],
                        "A unique ID distinguishes every student and links records reliably across tables.",
                    ),
                    (
                        "Write an SQL query to list the names of students in Year 11.",
                        [
                            "Use SELECT Name to choose the field.",
                            "Use FROM Students to choose the table.",
                            "Use WHERE Year = 11 to filter the records.",
                        ],
                        "SELECT Name FROM Students WHERE Year = 11;",
                    ),
                ],
                [
                    "Learn SQL keywords SELECT, FROM, WHERE, ORDER BY and INSERT.",
                    "Distinguish validation from verification clearly.",
                    "Use an example in answers about keys and relationships.",
                ],
                [
                    "Confusing primary and foreign keys.",
                    "Thinking validation guarantees the data is correct; it only checks rules.",
                    "Forgetting that many-to-many relationships need a link table.",
                ],
                [
                    ("What is a primary key?", "A field that uniquely identifies each record in a table."),
                    ("What is a foreign key?", "A field that links to the primary key of another table."),
                    ("What does a range check do?", "Checks that a value falls between specified limits."),
                    ("Which SQL clause filters rows?", "WHERE."),
                ],
                [
                    (
                        "Which field would be the best primary key for a library book table?",
                        ["Book title", "Author name", "ISBN", "Publisher"],
                        "C",
                        "ISBN",
                        "An ISBN is unique to each book, so it can identify a record.",
                    ),
                    (
                        "What is the main purpose of verification?",
                        ["To restrict values to a range", "To check that data has been copied or entered correctly", "To link two tables", "To sort records"],
                        "B",
                        "To check that data has been copied or entered correctly",
                        "Verification uses methods such as double entry or visual checks to catch mistakes.",
                    ),
                    (
                        "A many-to-many relationship between students and courses requires:",
                        ["A primary key only", "A link table", "No keys", "A single table with no relations"],
                        "B",
                        "A link table",
                        "A link table stores pairs of keys to connect the two tables.",
                    ),
                ],
            ),
            _topic(
                "boolean-logic",
                "Boolean logic",
                "Use logic gates, truth tables and Boolean expressions to analyse and design simple logic circuits.",
                [
                    ("Logic gates", [
                        "Boolean values are 1 (true) and 0 (false).",
                        "NOT inverts the input; AND outputs 1 only when both inputs are 1; OR outputs 1 when at least one input is 1.",
                        "NAND, NOR and XOR are derived gates: NAND is opposite of AND, NOR is opposite of OR, and XOR outputs 1 when inputs differ.",
                    ]),
                    ("Truth tables and expressions", [
                        "A truth table lists every input combination and the output for each.",
                        "Use brackets and operator precedence in Boolean expressions; A AND B OR C is usually read as (A AND B) OR C.",
                        "Logic diagrams show gates connected by wires; trace intermediate outputs for each input combination.",
                    ]),
                ],
                [
                    "AND: output 1 only when all inputs are 1.",
                    "OR: output 1 when at least one input is 1.",
                    "NOT: output is the opposite of the input.",
                    "XOR: output 1 when inputs are different.",
                    "A truth table with n inputs has 2^n rows.",
                ],
                [
                    (
                        "Complete the truth table for Q = A AND NOT B.",
                        [
                            "List inputs A, B: 00, 01, 10, 11.",
                            "Work out NOT B for each row: 1, 0, 1, 0.",
                            "AND A with NOT B: outputs 0, 0, 1, 0.",
                        ],
                        "Q outputs: 0, 0, 1, 0 for A,B = 00, 01, 10, 11.",
                    ),
                    (
                        "Why does an XOR gate give 1 when both inputs are 1?",
                        [
                            "Recall the truth table for XOR: output 1 only when inputs differ.",
                            "With inputs 1 and 1, the inputs are equal.",
                            "Therefore XOR outputs 0, not 1.",
                        ],
                        "It does not; XOR gives 0 when both inputs are equal.",
                    ),
                ],
                [
                    "Draw a truth table for every logic expression question.",
                    "Use the rule: AND needs all 1s; OR needs at least one 1.",
                    "Break complex circuits into intermediate signals.",
                ],
                [
                    "Confusing OR with XOR; OR gives 1 when both inputs are 1 as well.",
                    "Forgetting that NOT has one input.",
                    "Miscounting truth table rows for three inputs (there should be 8).",
                ],
                [
                    ("What is the output of AND gate when inputs are 1 and 0?", "0."),
                    ("What is the output of OR gate when inputs are 0 and 1?", "1."),
                    ("How many rows does a truth table with 3 inputs have?", "8 rows."),
                    ("What does XOR output when inputs are different?", "1."),
                ],
                [
                    (
                        "Which gate outputs 1 only when both inputs are 1?",
                        ["OR", "AND", "NOT", "XOR"],
                        "B",
                        "AND",
                        "An AND gate requires all inputs to be 1 for its output to be 1.",
                    ),
                    (
                        "What is the output of NOT(1 OR 0)?",
                        ["1", "0", "2", "Undefined"],
                        "B",
                        "0",
                        "1 OR 0 is 1; NOT 1 is 0.",
                    ),
                    (
                        "An XOR gate outputs 1 when:",
                        ["Both inputs are 0", "Both inputs are 1", "The inputs are different", "The inputs are the same"],
                        "C",
                        "The inputs are different",
                        "XOR means exclusive OR, so it outputs 1 only when the two inputs differ.",
                    ),
                ],
            ),
        ],
    ),
]
