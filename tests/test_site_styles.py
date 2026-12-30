import re
from app import app


def test_inherited_theme_and_guide_do_not_require_css_imports():
    with app.test_client() as client:
        for path in ('/chaseingreen/onboarding/aquafunded', '/products/chaseingreen',
                     '/chaseingreen/onboarding', '/chaseingreen/getting-started'):
            html = client.get(path).get_data(as_text=True)
            head = html.split('</head>')[0]
            assert '@import' not in head
            assert head.index('.site-header') < head.index('buttons.css') < head.index('data-oes-foundation')
            assert '--oes-background: #020617' in head
            assert 'data-oes-product-guide' in head and '.guide-actions' in head
            assert 'Inter,' in head
            assert '/static/css/style.css' not in head


def test_stylesheet_versions_and_privacy_links():
    with app.test_client() as client:
        for path in ('/privacy', '/drinks-with-friendz/privacy', '/trading-starter-guide', '/'):
            html = client.get(path).get_data(as_text=True)
            links = re.findall(r'href="(/static/css/[^"]+\.css[^"]*)"', html)
            assert links and all(re.search(r'\?v=[0-9a-f]{16}$', link) for link in links)
            if path.endswith('privacy'):
                assert any('privacy-policy.css?' in link for link in links)
            for link in links:
                with client.get(link) as response:
                    assert response.status_code == 200
                    assert response.mimetype == 'text/css'
