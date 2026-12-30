"""Release-facing routes, public facts, and metadata safeguards."""

from app import app
from chat.policy import PUBLIC_FACTS, public_facts_for
from chat.providers import ChatEvent
from chat.service import ChatService


def test_release_routes_and_destinations():
    client = app.test_client()
    for path in ('/', '/products', '/technology', '/business-solutions',
                 '/products/chaseingreen', '/chaseingreen/getting-started',
                 '/chaseingreen/onboarding', '/healthz'):
        assert client.get(path).status_code == 200, path
    assert client.get('/chaseingreen').location == '/products/chaseingreen'
    home = client.get('/').get_data(as_text=True)
    assert 'mailto:info@otisexecutionsystems.com' in home
    assert '/business-solutions' in home
    assert 'https://testflight.apple.com/join/CD35ByXj' in home
    guide = client.get('/products/chaseingreen').get_data(as_text=True)
    assert '$14.99' in guide and '$149.99' in guide
    assert 'Android is not available' in guide
    assert 'AquaFunded setup' in guide


def test_aquafunded_guide_keeps_verified_website_channel_and_screenshot_hold():
    client = app.test_client()
    overview = client.get('/products/chaseingreen').get_data(as_text=True)
    onboarding = client.get('/chaseingreen/onboarding').get_data(as_text=True)
    assert '/chaseingreen/onboarding/aquafunded' in overview
    assert '/chaseingreen/onboarding/aquafunded' in onboarding
    guide = client.get('/chaseingreen/onboarding/aquafunded').get_data(as_text=True)
    assert 'https://www.aquafunded.com/?afmc=121w' in guide
    assert 'rel="sponsored noopener"' in guide
    assert 'OES may earn a commission' in guide
    assert 'If assigned MatchTrader' in guide
    assert 'does not confirm a released AquaFunded connection' in guide
    assert '/static/images/chaseingreen/app-store-01.jpg' in guide
    assert 'Razer_Website_References' not in guide


def test_public_knowledge_status_and_confidentiality():
    facts = public_facts_for('How did NVIDIA and Jensen Huang inspire Eyeball?')
    for key in ('inception', 'nvidia_computing', 'jensen_huang',
                'eyeball_origin', 'technology_roadmap'):
        assert key in facts
    text = ' '.join(PUBLIC_FACTS.values()).lower()
    for expected in ('nvidia inception', 'jensen huang', 'aws', 'nemotron', 'quantum'):
        assert expected in text
    for private in ('auto trader', 'scout', 'broker integration', 'razer blade',
                    'internal financial'):
        assert private not in text
    assert 'endorsement' in PUBLIC_FACTS['inception']
    assert 'under evaluation' in PUBLIC_FACTS['technology_roadmap']


def test_social_cards_are_absolute_and_product_specific():
    client = app.test_client()
    for path, image in (('/', 'oes'), ('/?product=lottovate', 'lottovate'),
                        ('/?product=sportfolio', 'sportfolio'),
                        ('/?client=drinks-with-friendz', 'drinks-with-friendz'),
                        ('/products/chaseingreen', 'chaseingreen'),
                        ('/products/rush-and-risk', 'rush-and-risk')):
        page = client.get(path).get_data(as_text=True)
        assert f'https://otisexecutionsystems.com/static/images/social/{image}-1200x630.png' in page
        assert 'property="og:image:width" content="1200"' in page
        assert 'name="twitter:card" content="summary_large_image"' in page
    assert 'public TestFlight beta' in client.get('/?product=lottovate').get_data(as_text=True)
    assert 'images/social/oes-1200x630.png' in client.get('/?product=unknown').get_data(as_text=True)
    assert not any('nvidia-inception-member' in page for page in (
        client.get('/').get_data(as_text=True),
        client.get('/technology').get_data(as_text=True)))


def test_eyeball_nvidia_answers_are_selected_from_public_facts():
    class Provider:
        def stream(self, messages):
            yield ChatEvent('delta', {'text': '{"fact_ids":["inception","eyeball_origin","technology_roadmap"]}'})
            yield ChatEvent('done', {})

    events = list(ChatService(Provider()).stream(
        'Tell me about OES joining NVIDIA Inception and Eyeball.', [], {}))
    answer = ''.join(event.data.get('text', '') for event in events)
    assert events[-1].kind == 'done'
    assert 'joined NVIDIA Inception' in answer
    assert 'built and operated by OES' in answer
    assert 'Nemotron' in answer and 'under evaluation' in answer


def test_chaseingreen_gold_social_preview():
    from struct import unpack
    from urllib.parse import urlsplit

    client = app.test_client()
    path = '/?product=chaseingreen'
    origin = 'https://otisexecutionsystems.com'
    image = origin + '/static/images/social/chaseingreen-gold-1200x630.png'
    for agent in ('Twitterbot/1.0', 'LinkedInBot/1.0'):
        headers = {'User-Agent': agent}
        response = client.get(path, headers=headers)
        assert response.status_code == 200
        head, body = response.get_data(as_text=True).split('</head>', 1)
        assert f'property="og:url" content="{origin}{path}"' in head
        assert 'name="twitter:card" content="summary_large_image"' in head
        for key, prefix in [('property', 'og'), ('name', 'twitter')]:
            assert head.count(f'{key}="{prefix}:image"') == 1
            assert f'{key}="{prefix}:image" content="{image}"' in head
            assert f'{key}="{prefix}:title" content="ChaseINGreen | Go Gold"' in head
            assert f'{key}="{prefix}:description" content="Explore trade opportunities' in head
            assert f'{key}="{prefix}:image:alt" content="ChaseINGreen gold bull and bear.' in head
        assert 'https://apps.apple.com/us/app/chaseingreen/id6770096789' in body
        asset = client.get(urlsplit(image).path, headers=headers)
        assert asset.status_code == 200 and asset.mimetype == 'image/png'
        assert unpack('>II', asset.data[16:24]) == (1200, 630)
        asset.close()
