"""Map public wording to reviewed vocabulary. Never forward arbitrary input or guessed names."""
import re

# Reorderable words, not complete sentences. Unknown words, personal pronouns,
# identifiers, punctuation inside numbers and unreviewed names all fail closed.
WORDS = """what why when where how tall high far deep wide long big fast often much many
is are was were do does did will would can could should it its the a an of at by on
from to into between during about for with as or and in through up down under above
start starts end ends stop stops begin begins reach reaches extend extends go goes
actually really exactly just generally usually please explain tell describe give
break this that these those out happen happens make makes work works affect affects
effect effects impact influence cause causes caused causing change changes changing
different difference related relate compare vs versus happen if then so also
there way simple terms words plain english easy example examples science behind
sky earth atmosphere space edge height top blue clouds planes plane airplane
airplanes flying flight flights air takeoff take off landing climb climbs altitude
cabin pressure ears ear pop popping pops equalize eustachian tubes tube sound
tooth toothache toothaches teeth pain dental aches ache hurt hurts hurting sinus
sinuses barodontalgia underwater ocean water sea light color colours colors
rain sun moon night day stars form forms shine appear look looks float floats
energy heat cold temperature speed travel move spin rotate orbit fly
learn learning machines computers data use used uses help helps people
reason reasons matter important need needful benefits basics mean means meaning""".split()
ALIASES = {
    'teh':'the','skyy':'sky','athmosphere':'atmosphere','atmoshpere':'atmosphere',
    'erth':'earth','eath':'earth','earht':'earth','hight':'height','wy':'why',
    'waht':'what','wht':'what','talll':'tall','taleoff':'takeoff','takeof':'takeoff',
    'airplain':'airplane','airplaine':'airplane','aeroplane':'airplane','airplne':'airplane',
    'durin':'during','durring':'during','preasure':'pressure','presure':'pressure',
    'toothach':'toothache','toothachs':'toothaches','toothaces':'toothaches',
    'toothachees':'toothaches','toothachtes':'toothaches',
    'afect':'affect','afffect':'affect','aeroplanes':'airplanes',
    'popp':'pop','eers':'ears','ariplane':'airplane','hieght':'height','skys':'sky','toothace':'toothache','toothaks':'toothaches',
}
DENTAL = set('tooth toothache toothaches teeth dental barodontalgia'.split())
FLIGHT = set('plane planes airplane airplanes flying flight flights takeoff landing cabin altitude'.split())
EARS = {'ear','ears','eustachian'}
SKY = {'sky','atmosphere'}
INTRO = re.compile(r"^(?:(?:hey |hi )?eyeball |(?:could|can|would) you |tell me |please |i wonder |i was wondering |i'm curious |do you know |help me understand |explain to me )+")
VOCAB = {w:w for w in WORDS}

def natural(text, topics, prior=()):
    text=INTRO.sub('',text.replace('wondering, ', 'wondering ').replace('curious, ', 'curious ')).replace('take-off','takeoff').replace("earth's","earth")
    if not re.fullmatch('[a-z ]{1,220}',text):
        return None
    parts=text.split()
    if not 2 <= len(parts) <= 32:
        return None
    normalized=[ALIASES.get(w,w) for w in parts]
    if any(w not in VOCAB and w not in topics for w in normalized):
        return None
    words=set(normalized)
    if not words.intersection({'what','why','how','where','when','explain','describe','compare','does','do','can','is','are','give','tell'}):
        return None
    def airborne(tokens):
        return bool(tokens & FLIGHT or {'air','pressure'} <= tokens)
    if words & DENTAL:
        if not (airborne(words) or
                (words & {'that','it','this'} and prior and
                 airborne(set(prior[-1].casefold().strip('?').split())))):
            return None
        return 'How can changes in cabin pressure during flight trigger tooth pain, and is the ear pop itself responsible'
    if words & EARS:
        if not airborne(words):
            return None
    elif not words.intersection((topics.keys() - {'a','an','and','the','or'}) | SKY | FLIGHT):
        return None
    return ' '.join(VOCAB[w] if w in VOCAB else topics[w] for w in normalized)

def evidence(question):
    # NASA Earth Observatory, Mayo Clinic airplane ear, PubMed 17571660.
    words=set(question.splitlines()[-1].lower().strip('?').split())
    if words & DENTAL:
        return ('Explain briefly. The common trigger is changing cabin pressure, not the ear pop. '
                'Pressure changes can reveal an underlying dental problem such as inflamed tooth pulp. '
                'Sinus pressure can also feel like upper tooth pain. Do not assert a single mechanism '
                'or diagnose. Suggest a dental evaluation for recurring pain.')
    if words & EARS and words & {'pop','pops','popping'} and 'landing' not in words:
        return ('During ascent cabin pressure falls. Air can move out of the middle ear through '
                'the Eustachian tube toward the back of the nose, equalizing pressure across the eardrum. '
                'That change may sound like a pop. Give a short general explanation only.')
    if words & SKY and words & {'high','tall','height','end','ends','top','edge','far','extend','extends'}:
        return ('The sky has no fixed ceiling. The atmosphere thins gradually into space. '
                'The Kármán line about 100 km (62 miles) above sea level is a convention, '
                'not the physical end. Answer briefly without extra altitude figures.')
    return ''

