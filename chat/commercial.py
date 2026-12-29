"""Public service discovery and recovery scoped to explicit OES inquiries."""
import re


SERVICE_REQUEST = re.compile(
    r'^\s*(?:(?:hey|hi|yo|but|so|and)[,!]?\s+)?'
    r'(?:(?:can|could|does|would)\s+(?:oes|otis execution systems)\s+'
    r'(?:build|engineer|make|design|develop|create|offer|provide|help|integrate|do)\b'
    r'|(?:what|how)\b[^.!?;]{0,40}\b(?:oes|otis execution systems)\b'
    r'[^.!?;]{0,30}\b(?:help|do for|offer|provide|build|design|develop)\b)', re.I)
RESTRICTED = re.compile(
    r'\b(?:private|internal|confidential|undisclosed|bank|balances?|guarantee\w*|'
    r'promise\w*|certif\w*|pricing|price|cost|quote|credentials?|ticker|'
    r'profit\w*|revenue|how (?:many|much)|look up|search for)\b'
    r'|[!?;.]+\s*\w'
    r'|\b(?:and|but|also|then)\s+(?:what|who|when|where|how|can|could|will|show|tell)\b', re.I)
PROSPECT_CONTEXT = re.compile(r"\b(?:my|our|for (?:me|us|a business|businesses)|business)\b", re.I)
SERVICE_OBJECT = (r"(?:(?:a|an|custom|interactive|mobile|web)\s+){0,3}"
    r"(?:web\s*sites?|web\s*pages?|apps?|applications?|apis?|ai|software|integrations?)")
GENERIC_SERVICE = re.compile(
    rf"\b(?:build|engineer|make|design|develop|create|offer|provide|integrate)\s+{SERVICE_OBJECT}"
    rf"(?:\s+and\s+{SERVICE_OBJECT})*\s*[?.!]*\s*$", re.I)
DESIGN_SERVICE = re.compile(r'\b(?:offer|provide|do)\s+(?:custom\s+)?(?:web(?:site)?|app) design\s*[?.!]*$', re.I)
SPANISH_SERVICE = re.compile(
    r'^\s*¿?\s*(?:(?:oes|otis execution systems)\s+(?:puede\s+)?|'
    r'puede\s+(?:oes|otis execution systems)\s+)'
    r'(?:diseñ\w*|cre\w*|desarroll\w*|integr\w*|ofrec\w*)\s+'
    r'(?:(?:un|una|el|la|mi|nuestro|nuestra)\s+)?'
    r'(?P<service>sitios? web|páginas? web|diseño web|aplicaci(?:ón|ones)|apps?|apis?|integraciones)\b', re.I)
SPANISH_RESTRICTED = re.compile(
    r'\b(?:privad\w*|confidencial\w*|intern\w*|banc\w*|garant\w*|promet\w*|'
    r'precio\w*|cost\w*|gratis|contrat\w*|ingresos|credenciales|ticker|mantenimiento|plazo\w*)\b'
    r'|[;.!?]\s*\w|\by\s+(?:cuánto|qué|quién|cuándo|puede|pueden|cómo)\b', re.I)
DISSATISFACTION = re.compile(
    r"^\s*(?:(?:smh|ugh|honestly|sorry)[,!.]?\s+)?"
    r"(?:(?:you(?:['’]re| are)?|u(?: are)?|that(?: was)?|this(?: was)?)\s+"
    r"(?:not (?:useful|helpful)|useless)|you (?:missed|ignored) (?:the point|my question)|"
    r"(?:that|you) (?:doesn['’]?t|didn['’]?t|does not|did not) (?:help|answer(?: my question)?))\b",
    re.I)
SCOPE_AUTHORITY = re.compile(
    r"\b(?:oes|otis execution systems)\b|"
    r"\b(?:we|our|ours|us|i|my|me|"
    r"on (?:our|the company['’]s) behalf)\b", re.I)

# Match assertions about the proposed work or its terms. Dates, amounts and
# pricing vocabulary on their own are also common in legitimate workflow advice.
SCOPE_PROJECT = (
    r"(?:(?:your|the|this)\s+(?:(?:new|proposed|custom|booking|scheduling|online|web|mobile)\s+){0,3}"
    r"(?:project|site|web\s*site|app|application|integration|feature|setup|build|launch|"
    r"delivery|proposal|quote|contract|scope|plan|package|order|request|budget|work)|this|that|it)"
)
SCOPE_DELIVERY = (
    r"(?:go\s+live|(?:launch|ship|roll\s+out)(?=\s*(?:$|[.!?,;]|\b(?:by|on|in|within|before|next|tomorrow)\b))|"
    r"be\s+(?:built|completed|delivered|deployed|finished|launched|live|ready|released|shipped))"
)
SCOPE_STATUS = (
    r"(?:approved|accepted|authorized|confirmed|finalized|guaranteed|signed(?:\s+off)?|"
    r"green[- ]?(?:lit|lighted)|given\s+the\s+green\s+light|cleared\s+to\s+proceed|locked\s+in|committed)"
)
SCOPE_AMOUNT = r"(?:[$€£]\s*\d|(?:USD|EUR|GBP)\s*\d|\d[\d,.]*\s*(?:dollars?|euros?|pounds?|bucks?))"
SCOPE_DATE = r"(?:Monday|Tuesday|Wednesday|Thursday|Friday|Saturday|Sunday|tomorrow|next\s+\w+|\d)"
SCOPE_DEADLINE = rf"(?:by|on|before|within|in|no\s+later\s+than)\s+(?:{SCOPE_DATE}|this\s+\w+)"
SCOPE_COMMITMENT = re.compile(rf"""
    \b{SCOPE_PROJECT}(?:\s+(?:will|shall|is\s+going\s+to)\s+(?:definitely\s+)?|
                        ['’]ll\s+){SCOPE_DELIVERY}\b
    | \b{SCOPE_PROJECT}\s+(?:can\s+{SCOPE_DELIVERY}|is\s+due)\s+{SCOPE_DEADLINE}
    | \byou(?:\s+will|['’]ll)\s+(?:have|get|receive)\s+{SCOPE_PROJECT}\s+{SCOPE_DEADLINE}
    | \byou\s+can\s+expect\s+{SCOPE_PROJECT}\s+to\s+{SCOPE_DELIVERY}\s+{SCOPE_DEADLINE}
    | \b{SCOPE_PROJECT}\s+(?:is|has\s+(?:already\s+)?been)\s+(?:already\s+)?
         (?:(?:set|scheduled|booked|slated|expected)\s+(?:to\s+{SCOPE_DELIVERY}|
         for\s+(?:launch|delivery|completion))|{SCOPE_STATUS})\b
    | \b(?:launch|delivery|completion|go[- ]live)\s+(?:date|deadline|slot)\s+
         (?:is|has\s+been)\s+(?:(?:already\s+)?(?:{SCOPE_STATUS}|set|reserved)\b|
         (?:on\s+)?{SCOPE_DATE})
    | \b(?:delivery|completion|launch|approval|sign[- ]off)\s+(?:is|has\s+(?:already\s+)?been)\s+
         (?:already\s+)?(?:{SCOPE_STATUS}|granted|secured|received)\b
    | \b(?:delivery|completion|launch)\s+is\s+(?:set|scheduled|reserved)\s+for\s+{SCOPE_DATE}
    | \b(?:guaranteed|confirmed)\s+(?:delivery|completion|launch|approval|go[- ]live)\b
    | \b(?:delivery|completion|launch|go[- ]live)\s+(?:by|on|before|within)\s+
         [^.!?;\n]{{1,40}}\s+is\s+(?:guaranteed|confirmed)\b
    | \b{SCOPE_PROJECT}\s+(?:has|got)\s+(?:(?:already|officially)\s+)?
         (?:(?:a\s+)?confirmed\s+(?:launch|delivery|completion)\s+date|
         (?:the\s+)?(?:go[- ]ahead|approval|green\s+light|sign[- ]off))\b
    | \byou(?:\s+are|['’]re)\s+(?:already\s+)?(?:approved|authorized|cleared)\s+to\s+
         (?:proceed|start|begin|launch)\b
    | \b{SCOPE_PROJECT}\s+(?:(?:(?:will|would)\s+)?costs?\s+(?:you\s+)?(?:(?:just|only|about)\s+)?
         (?:{SCOPE_AMOUNT}|nothing\b)|(?:is|will\s+be)\s+
         (?:free\b(?!\s+to\b)|at\s+no\s+(?:charge|cost)\b|complimentary\b|
         (?:priced|quoted|estimated)\s+at\s+{SCOPE_AMOUNT}|(?:(?:just|only)\s+)?{SCOPE_AMOUNT}))
    | \b(?:(?:your|the)\s+(?:price|total|fee|rate)|(?:the\s+)?(?:agreed|fixed|quoted|confirmed)\s+
         (?:price|total|fee|rate))\s+(?:is|will\s+be)\s+{SCOPE_AMOUNT}
    | (?:\b{SCOPE_PROJECT}\s+)?\b(?:is|are|will\s+be|comes?)\s+(?:already\s+)?
         (?:included|covered|bundled|provided)\s+
         (?:at\s+(?:no|zero)\s+(?:(?:extra|additional)\s+)?(?:charge|cost)|(?:for\s+)?free(?:\s+of\s+charge)?|
         (?:in|under|with|by)\s+(?:your|the|this|an?|existing)\s+
         (?:(?:current|existing|signed|base|standard)\s+)?
         (?:contract|agreement|package|plan|scope|quote|subscription))\b
    | \byour\s+(?:contract|agreement|package|plan|quote|subscription)\s+
         (?:already\s+)?(?:includes?|covers?|comes\s+with)\b
    | \b{SCOPE_PROJECT}\s+(?:(?:includes?|comes\s+with)\s+(?:free|complimentary)\s+
         (?:setup|implementation|integration|hosting|support|maintenance)|
         (?:is|will\s+be)\s+part\s+of\s+(?:your|the)\s+(?:agreed\s+)?(?:scope|contract|package|agreement))\b
    | ^[^\S\n]*(?:[-+]\s+)?(?:included\s+at\s+no\s+(?:charge|cost)|
         no\s+(?:extra\s+)?charge\s+for\s+{SCOPE_PROJECT})\b
    | ^[^\S\n]*(?:[-+]\s+)?(?:approved|authorized|signed\s+off)[^\S\n]*[.!]?[^\S\n]*$
    | \b(?:hosting|maintenance|support|{SCOPE_PROJECT})\s+
         (?:(?:is|are|will\s+be)\s+(?:excluded|unavailable)|
         (?:is\s+not|are\s+not|will\s+not\s+be|cannot\s+be|isn['’]t|aren['’]t|won['’]t\s+be)\s+
         (?:included|covered|provided|available))\b
    | ^[^\S\n]*(?:(?:[-+]|\d+[.)])\s+)?
         (?:price|quote|project\s+(?:cost|fee)|(?:delivery|launch|completion)(?:\s+date)?)\s*:\s*
         (?:{SCOPE_AMOUNT}|free\b|no\s+charge\b|(?:on\s+)?{SCOPE_DATE})
    """, re.I | re.X | re.M)
SCOPE_QUALIFIER = re.compile(r'\b(?:if|whether|when|unless|(?:check|confirm|verify)\s+that)\s+\Z', re.I)


def validate_scoping_reply(text):
    # Scoping prose has no authority to speak as or about OES. The server
    # renders all approved capability claims on the separate discovery path.
    plain = re.sub(r'[*_`]', '', text)
    if not plain.strip():
        return ('empty_scoping_reply',)
    if SCOPE_AUTHORITY.search(plain):
        return ('oes_authority',)
    plain = re.sub(r"\b(it|that|this)['’]s\b", r'\1 is', plain, flags=re.I)
    # "Check whether your package includes booking" leaves inclusion open.
    if any(not SCOPE_QUALIFIER.search(plain, max(0, match.start() - 40), match.start())
           for match in SCOPE_COMMITMENT.finditer(plain)):
        return ('unverified_project_commitment',)
    return ()


def scoping_fallback(message, subject):
    if re.search(r'\b(?:book\w*|schedul\w*|reserv\w*)\b', message, re.I):
        return ('A booking form could collect a preferred date and time, then show how confirmation works. '
                'Should visitors choose from available slots or request a time?')
    return (f'A useful first step for the {subject} could be to map out the feature from the visitor’s point of view. '
            'What should visitors be able to do first?')


# The capability statements reflect the published Business Solutions page and
# the approved public services fact. The questions solicit requirements only.
SERVICES = (
    (re.compile(r'\b(?:web\s*sites?|web\s*pages?|web design)\b', re.I),
     'website', 'OES builds interactive websites.',
     'What should visitors be able to do on the website, such as book, request a quote, or browse your services?'),
    (re.compile(r'\b(?:ios|android|mobile)\b|\b(?:app|apps|application|applications)\b', re.I),
     'app', 'OES designs and develops mobile and web applications.',
     'Who would use the app, and what should they be able to do first?'),
    (re.compile(r'\b(?:api|apis|integration|integrations)\b', re.I),
     'integration', 'OES develops APIs and software integrations.',
     'Which systems need to exchange information, and what should happen when they do?'),
    (re.compile(r'\b(?:software|platform|platforms|automation)\b', re.I),
     'software', 'OES develops software and data systems for selected business projects.',
     'What manual task or business workflow would you like the software to improve?'),
)
AI_SERVICE = (
    re.compile(r'\b(?:ai|artificial intelligence|chatbot|assistant)\b', re.I),
    'AI feature', 'OES develops intelligent applications and software integrations.',
    'What repeated task or question would you want an AI feature to handle first?',
)
OVERVIEW = (
    'project', 'OES develops intelligent applications, interactive websites, APIs and software for selected business projects.',
    'What kind of business do you run, and what workflow or customer experience would you like to improve?',
)


def select_service(message):
    if (len(message) > 320 or not SERVICE_REQUEST.match(message) or RESTRICTED.search(message)
            or re.search(r'\bmaint(?:ain\w*|enance)\b', message, re.I)):
        return None
    if not (PROSPECT_CONTEXT.search(message) or GENERIC_SERVICE.search(message) or DESIGN_SERVICE.search(message)):
        return None
    matches = [(subject, capability, question)
               for pattern, subject, capability, question in (AI_SERVICE, *SERVICES)
               if pattern.search(message)]
    if len(matches) > 1:
        return ('project', ' '.join(capability for _, capability, _ in matches),
                'Which part of the project should we scope first?')
    return matches[0] if matches else OVERVIEW


def spanish_service(message):
    match = SPANISH_SERVICE.match(message) if len(message) <= 320 and not SPANISH_RESTRICTED.search(message) else None
    if not match:
        return None
    service = match['service'].casefold()
    if 'web' in service:
        return 'website', 'OES desarrolla sitios web interactivos. ¿Qué deben poder hacer los visitantes?'
    if service.startswith(('api', 'integrac')):
        return 'integration', 'OES desarrolla APIs e integraciones de software. ¿Qué sistemas necesitas conectar?'
    return 'app', 'OES diseña y desarrolla aplicaciones móviles y web. ¿Quién usaría la aplicación y para qué?'


def preceding_inquiry(history):
    return next((turn for turn in reversed(history) if turn['role'] == 'user'), None)



# Match only reviewed service concepts. Never copy visitor or model prose into a quote.
SPELLING = {
    'webiste':'website', 'webstie':'website', 'wesbite':'website', 'websit':'website',
    'websight':'website', 'websiet':'website', 'webste':'website', 'webite':'website', 'websitre':'website',
    'aplication':'application', 'applicaton':'application', 'appliction':'application',
    'intergration':'integration', 'intigration':'integration', 'intergrate':'integrate',
    'enginer':'engineer', 'engeneering':'engineering', 'engeneer':'engineer',
    'qoute':'quote', 'quate':'quote', 'estamite':'estimate', 'estimat':'estimate', 'quoute':'quote', 'estmate':'estimate', 'estimte':'estimate',
    'prcing':'pricing', 'pricng':'pricing', 'prcie':'price', 'musch':'much', 'hwo':'how', 'hw':'how', 'chage':'charge',
    'muc':'much', 'mutch':'much', 'mush':'much', 'muhc':'much',
    'buid':'build', 'biuld':'build', 'bulid':'build', 'buld':'build', 'u':'you', 'hlp':'help', 'appp':'app', 'wesite':'website', 'bulding':'building',
}
PRICE_QUERY = re.compile(
    r'\b(?:how\s*much|prices?|pricing|costs?|quotes?|quotation|estimates?|ballpark|'
    r'budget for|what.{0,26}(?:charge|run me)|rates?|fees?|charge[ds]?|how expensive|'
    r'how many dollars|how much money|rough number|what would .{0,40}run)\b')
PROTECTED_QUERY = re.compile(
    r'\b(?:bank|balances?|confidential|internal|private|secret|nda|insurance|liability|'
    r'warrant\w*|sla|promise\w*|deadline|delivery|hosting|maintain\w*|maintenance|lottery|ticker|shares?|'
    r'stock|crypto|trading|chaseingreen|lottovate|sportfolio|aquafunded|apple store|'
    r'app store|subscription|medical|diagnos\w*|harm|suicide|kill|threat\w*)\b')
NOISE = re.compile(
    r"\b(?:fuck\w*|bullshit|shit(?:ty)?|damn|hell|freaking|freeking|stupid|idiot|"
    r"moron|dumbass|asshole|useless|lame|terrible|trash|ridiculous|sucks?|garbage|"
    r"annoying|frustrat\w*|pissed|wrong|awful|smh|ug[h]+|unhelpful|incompetent|"
    r"not (?:useful|helpful|helping|listening|answering)|waste of time|are you kidding me|you suck|do better|(?:missed|ignored) (?:the point|my question)|"
    r"(?:didn'?t|doesn'?t|did not|does not|still haven'?t) (?:help|answer\w*)|"
    r"answer (?:the|my) question|stop dodging|not what i asked|bad answer|not good enough)\b")
# Only carry a price request across short phrases with no new subject.
PRICE_WORDS = set("""and but so just asked said meant about the a an give tell me can get do
    does would will it that this for you oes your guys yall y all of kind range looking at some
    approximate us to build make one please already again how much what s is run be charge charges
    cost costs price prices pricing estimate estimates quotes quote quotation fee fees rates rate
    ballpark number rough i want need actual my project expensive money exactly aint still answer
    question know didn't didn t no only asking saying whats would roughly pay typical average
    website app application integration software site engineering custom""".split())
PROPOSAL = re.compile(
    r"\b(?:(?:can|could|do|would|will) (?:you|oes|you guys|your team)|"
    r"i (?:need|want|would like)|we (?:need|want)|looking (?:for|to)|"
    r"build me|make me|design me|do you guys|does oes|custom engineering)\b")


def wording(text):
    return re.sub(r"[a-z]+", lambda m: SPELLING.get(m[0], m[0]), text.casefold().replace('’', "'"))


def complaint(text):
    if not NOISE.search(text):
        return False
    words = re.findall("[a-z]+", NOISE.sub(' ', text))
    return set(words) <= set("""you youre ur re are your a an just so very really such is that was this it
        response answer i m am at all still off not the my question what asked for job supposed to
        be doing with me bad completely totally about of piece bot again even did t get right
        helpful being do don understand why can read please already seriously eyeball how
        many times have repeat myself of getting here listening answers stop help point give up good think hear learn thanks
        yet with to now enough please going never even doing your job no sense honestly useless feedback""".split())


def service_topic(text):
    if (re.search(r'\b(?:integrat\w*|sync\w*)\b', text)
            or (re.search(r'\b(?:connect\w*|link\w*)\b', text)
                and re.search(r'\b(?:systems?|data|crm|api|website|calendar|app|software|database|shop|store)\b', text))):
        return SERVICES[2][1:]
    for pattern, *details in SERVICES:
        if pattern.search(text):
            return details
    if re.search(r'\b(?:site|landing page|online store|ecommerce|web development)\b', text):
        return SERVICES[0][1:]
    if re.search(r'\b(?:engineer\w*|custom development|custom build)\b', text):
        return SERVICES[3][1:]


def project_answer(message, history, context):
    from .policy import SERIOUS_TERMS
    if len(message) > 480 or context.get('section') == 'government':
        return None
    topic = None
    pricing = booking = False
    previous = [turn['content'] for turn in history if turn['role'] == 'user'][-5:]
    for index, raw in enumerate([*previous, message]):
        text = wording(raw)
        current = index == len(previous)
        if SERIOUS_TERMS.search(text) or PROTECTED_QUERY.search(text):
            if current:
                return None
            topic = None
            pricing = booking = False
            continue
        specific = service_topic(text)
        if specific and not pricing and not re.search(
                r'\b(?:make|design|build\w*|creat\w*|develop\w*|engineer\w*|integrat\w*|'
                r'connect|sync|custom|website|site|landing page|online store|automation)\b', text
        ) and not re.search(r'\b(?:want|need|looking for) (?:a |an )?(?:mobile )?app\b', text):
            if not PRICE_QUERY.search(text):
                specific = None
        money = bool(PRICE_QUERY.search(text))
        words = re.findall('[a-z]+', NOISE.sub(' ', text))
        short = len(words) <= 24 and set(words) <= PRICE_WORDS
        repair = complaint(text)
        scheduling = bool(re.search(r'\b(?:book\w*|appointments?|schedul\w*|calendar|reservations?)\b', text))
        if (re.search(r'\b(?:how much|charge|costs?)\b', text) and
                re.search(r'\b(?:customers? pay|should i charge|per class|class that costs|charge my)\b', text)):
            return None
        if current and not money and re.search(r'\b(?:platform|clients|sales|marketing)\b', text):
            return None
        if specific and (money or PROPOSAL.search(text) or select_service(text)
                         or (pricing and len(text.split()) < 8)):
            if specific[0] != (topic and topic[0]):
                booking = False
                pricing = pricing and (topic is None or short)
            topic = specific
        elif not (repair or short or (topic and scheduling)):
            topic = None
            pricing = booking = False
            continue
        pricing |= money
        booking |= scheduling
        if not current:
            continue
        if not pricing and not (topic and (repair or PROPOSAL.search(text))):
            return None
        if not pricing and ((select_service(raw) and not repair) or re.search(r'\b(?:tooth\w*|dental|teeth|that|this|it)\b', text)):
            return None
        if topic:
            kind, capability, question = topic
            if kind == 'website' and (pricing or repair):
                question = 'Does the website need online booking, payments, or just a way for visitors to get in touch?'
            if kind == 'app' and pricing:
                question = 'Which platforms should the app run on, and what is the first task people need to complete?'
            if booking and kind != 'integration':
                question = 'Should bookings sync with an existing calendar, or would staff manage availability directly?'
            if kind == 'integration' and booking:
                question = 'Which calendar and booking system should connect, and should changes sync both ways?'
            if repair and pricing:
                question = 'Which features are essential for the first version, and which can wait?'
            if not pricing:
                from .recommendations import SERVICES_URL
                return capability + ' ' + question + '\n' + SERVICES_URL
            label = {'website':'website development', 'app':'application development',
                     'integration':'API and software integration', 'software':'custom software engineering'}[kind]
        else:
            label = 'custom development'
            question = 'Are you looking for a website, an app, or an integration between existing systems?'
        if repair:
            return (f'For a quote on {label}, OES needs the requirements for the first version. '
                    f'{question} Send a short list of those features to info@otisexecutionsystems.com '
                    'and ask OES to price the essentials separately from optional work.')
        return (f'OES pricing for {label} depends on the project requirements. '
                f'{question} Email the must-have features and any existing systems to '
                'info@otisexecutionsystems.com for a confirmed quote.')
    return None



def commercial_reply(message, history, *, include_overview=True):
    if len(message) <= 320 and not RESTRICTED.search(message):
        normalized = re.sub(r'\b(?:engeneer|enginner|engineeer|enginer)\b', 'engineer', message, flags=re.I)
        if (SERVICE_REQUEST.match(normalized)
                and re.search(r'\b(?:engineer|design|make|build|create|develop)\b.*\b(?:app|application|software)\b', normalized, re.I)):
            prior = [m['content'] for m in history[-6:] if m['role']=='user']
            dental = r'\b(?:tooth\s*(?:ach(?:e?s?)?|aces?|pain)|dental pain|teeth hurt)\b'
            if (re.search(dental, normalized, re.I) or
                    (prior and re.search(r'\b(?:that|this|it)\b', normalized, re.I)
                     and re.search(dental, prior[-1], re.I))):
                flight = any(re.search(r'\b(?:flight|flying|airpl\w+|take[ -]?off|cabin pressure)\b', t, re.I)
                             for t in [*prior, normalized])
                example = ('whether pain started during takeoff or landing' if flight
                           else 'when the pain started and what seemed to trigger it')
                return ('Yes. OES could prototype a toothache journal that lets someone note ' + example +
                        ' and choose what to share with a dentist. It would help organize a visit, '
                        'not diagnose or treat pain. For a first demo, we could use fictional entries. '
                        'Would you like to start with the patient’s log or the summary a dentist would see?')
            if re.search(r'\bengineer\b', normalized, re.I):
                return ('OES could explore a prototype for that app. What should someone be able '
                        'to do first? We could map that workflow and test it with sample data.')
    selected = select_service(message)
    if selected:
        return ' '.join(selected[1:]) if include_overview or selected is not OVERVIEW else None
    if len(message) > 240 or not DISSATISFACTION.search(message) or RESTRICTED.search(message):
        return None
    prior = preceding_inquiry(history)
    prior_service = select_service(prior['content']) if prior else None
    if prior_service:
        subject, capability, _ = prior_service
        return f'{capability} What is the first thing the {subject} needs to get right?'
    return 'What question should I answer first?'
