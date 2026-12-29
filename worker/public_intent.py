"""Only reconstruct public questions from reviewed language and topic constants."""
import re
from .knowledge import natural

FACTS = """Otis Execution Systems LLC (OES) is based in Detroit, Michigan.
OES builds apps, APIs, automation and data systems. Eyeball helps website visitors.
ChaseINGreen is an iPhone and iPad app for planning risk and journaling trades.
It is available on the App Store. It is not a broker and cannot guarantee profit.
For new traders suggest the Trading Starter Guide and paper practice.
For OES onboarding select Match-Trader only at AquaFunded checkout. If unavailable stop before paying.
AquaFunded simulated programs have fees and loss limits. Aqua Perps is separate.
Lottovate is an iOS lottery assistant in testing with no guaranteed outcome.
Sportfolio is a multi-sport platform in field testing starting with baseball.
Rush or Risk has an Apple TestFlight beta. Do not invent features, pricing or links.
Do not provide personalized trading advice. Never ask for account details."""

TOPICS = """OES|Otis Execution Systems|Eyeball|ChaseINGreen|Lottovate|Sportfolio|Rush or Risk|the Trading Starter Guide|trade journaling|paper trading|risk management|compound interest|saving|budgeting|planning|probability|statistics|math|gravity|rain|the sky|clouds|the ocean|weather|thunder|lightning|rainbows|snow|planets|the moon|the sun|stars|space|black holes|the solar system|solar panels|wind turbines|electricity|batteries|energy|photosynthesis|machine learning|deep learning|artificial intelligence|AI|automation|robots|software|computers|programming|the internet|websites|apps|APIs|data systems|databases|technology|business|customer service|customer onboarding|product design|time management|teamwork|productivity|learning|reading|writing|poetry|creativity|sports|baseball|basketball|football|Detroit|Michigan|travel|gardening|trees|plants|cats|dogs|birds|coffee|tea|food|a lighthouse|a robot|a dragon|a penguin|a cat|a dog|a computer|a programmer|an astronaut""".split('|')
FORMS = """what is|what are|what does|what do|how does|how do|why is|why are|where is|explain|describe|define|tell me about|teach me about|introduce me to|give me an example of|give me a fun fact about|tell me a fact about|tell me a joke about|write a short story about|write a poem about|how can I learn about|how can I get started with|how do I get started with|how can I use|how do I use|what can I do with|what are the benefits of|what is the purpose of|compare|what is the difference between|qué es|cómo funciona|explícame|háblame de|qu'est-ce que|comment fonctionne|explique|was ist|wie funktioniert|o que é|como funciona|che cos'è|come funziona""".split('|')
ENDINGS = """work|works|do|build|offer|help|help beginners|help traders|based|located|used for|useful|important|form|blue|for beginners|in simple terms|in plain English|in one sentence|in Spanish|in French|in German|in Portuguese|in Italian|en español|en français""".split('|')
GREETINGS = """hi|hello|hello there|hey|hey there|good morning|good afternoon|good evening|how are you|how are you doing|what can you do|how can you help|what do you do|who are you|who is Eyeball|are you AI|what is your name|tell me a joke|make me laugh|tell me something interesting|tell me a fun fact|tell me a story|thanks|thank you|hola|hola cómo estás|qué puedes hacer|bonjour|comment ça va|salut|hallo|guten tag|ciao|olá|こんにちは|你好|مرحبا|नमस्ते""".split('|')
FOLLOW = ['tell me more','give me an example','explain that more simply','explain that in Spanish','why','what else','say that in French','make it shorter']

def index(values):
    return {s.casefold():s for s in values}

def alternatives(values):
    return '(' + '|'.join(map(re.escape, sorted(index(values), key=len, reverse=True))) + ')'

PATTERN = re.compile(alternatives(FORMS)+' '+alternatives(TOPICS)+
                     '(?: (?:and|with|vs|versus) '+alternatives(TOPICS)+
                     ')?(?: '+alternatives(ENDINGS)+')?')
SALUTATIONS = index(GREETINGS)
for greeting in GREETINGS:
    for name in ('Eyeball','OES','OES Eyeball'):
        for phrase in (greeting+' '+name, name+' '+greeting):
            SALUTATIONS[phrase.casefold()] = phrase
FORM, TOPIC, END = map(index, (FORMS,TOPICS,ENDINGS))

PUBLIC_WORDS = index(word for topic in TOPICS for word in topic.split()
                     if word.casefold() not in {'i','my','me','you'})


def canonical(text, reviewed, prior=()):
    if not isinstance(text,str) or len(text)>240:
        return None
    text=' '.join(text.casefold().strip(' ¿¡?!.').split())
    if text in reviewed:
        return next(q for q in reviewed if q==text)
    text=text.replace(', ', ' ')
    if text in SALUTATIONS:
        return SALUTATIONS[text]
    text=re.sub(r'^(?:hey eyeball |eyeball |please |can you |could you )','',text)
    match=PATTERN.fullmatch(text)
    if not match:
        return natural(text, PUBLIC_WORDS, prior)
    form,topic,other,end=match.groups()
    return FORM[form]+' '+TOPIC[topic]+(' and '+TOPIC[other] if other else '')+(' '+END[end] if end else '')

def intent(messages, reviewed):
    if len(messages) not in (2,4,6,8) or messages[0].get('role')!='system':
        return None
    questions=[]
    for i,item in enumerate(messages[1:]):
        if item.get('role') != ('assistant' if i%2 else 'user'):
            return None
        if i%2:
            continue  # Never transmit assistant history.
        text=item.get('content')
        question=canonical(text,reviewed,questions)
        if not question and questions and isinstance(text,str):
            question=index(FOLLOW).get(text.casefold().strip(' ?!.'))
        if not question:
            return None
        questions.append(question+'?')
    return '\n'.join(questions)


def language_instruction(question):
    text = question.casefold()
    for language, prefixes in (
        ('French', ('explique ', "qu'est-ce que ", 'comment fonctionne ', 'bonjour', 'salut', 'comment ça va')),
        ('Spanish', ('qué ', 'cómo ', 'explícame ', 'háblame ', 'hola')),
        ('Portuguese', ('olá', 'o que é ', 'como funciona ')),
        ('Italian', ('ciao', 'che cos', 'come funziona ')),
        ('German', ('was ist ', 'wie funktioniert ', 'hallo', 'guten tag')),
    ):
        if text.startswith(prefixes):
            return 'Reply in ' + language + ' unless the user requests a different language.'
    return 'Use the language requested by the visitor.'
