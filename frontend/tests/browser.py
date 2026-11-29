"""Parcours synthétiques dans Chromium. Lancer la console Python sur 8765 au préalable."""
import json
import os
from pathlib import Path
from playwright.sync_api import expect, sync_playwright

BASE = os.environ.get('SOC_TEST_URL', 'http://127.0.0.1:8765')
DOCS = Path(__file__).resolve().parents[1] / 'docs'


def verify_azure(p):
    p.goto(BASE + '/azure')
    cidr = p.get_by_label('CIDR du laboratoire')
    mac = p.get_by_label('MAC de l’interface')
    upload = p.get_by_label('Export VNet Flow Logs')
    analyze = p.get_by_role('button', name='Analyser le fichier')
    record = {'flowLogVersion': 4, 'category': 'FlowLogFlowEvent', 'macAddress': '020000000006',
              'flowRecords': {'flows': [{'flowGroups': [{'rule': 'Exemple synthétique',
                  'flowTuples': ['1767225900000,10.0.0.6,203.0.113.1,48000,443,6,O,E,NX,10,50000000,3,90']}]}]}}
    upload.set_input_files({'name': 'synthetique.json', 'mimeType': 'application/json',
                            'buffer': json.dumps({'records': [record]}).encode()})
    cidr.fill('10.0.0.6/32')
    mac.fill('invalide')
    analyze.click()
    expect(p.get_by_role('alert')).to_contain_text('MAC invalide')
    mac.fill('02:00:00:00:00:06')
    analyze.click()
    expect(p.locator('.source-strip')).to_contain_text('synthetique.json')
    expect(p.get_by_role('cell', name='Volume sortant')).to_be_visible()
    with p.expect_download() as ecs:
        p.get_by_role('button', name='Exporter ECS').click()
    event = json.loads(ecs.value.path().read_text())
    assert event['event']['kind'] == 'alert' and 'destination' not in event
    with p.expect_download() as native:
        p.get_by_role('button', name='Exporter JSON').click()
    envelope = json.loads(native.value.path().read_text())
    assert envelope['schema'] == 'smart_ids.alerts.v1'
    assert event['event']['id'] == envelope['alerts'][0]['id']
    assert event['smart_ids']['value'] == 50_000_000
    p.get_by_role('link', name='Voir le tableau de bord').click()
    expect(p.get_by_text('synthetique.json', exact=False)).to_be_visible()
    expect(p.locator('.kpis strong')).to_have_text(['1','1','50 Mo','1'])
    p.screenshot(path=DOCS / 'overview-desktop.png')
    p.set_viewport_size({'width':390,'height':844})
    p.screenshot(path=DOCS / 'overview-mobile.png')
    p.set_viewport_size({'width':1440,'height':1000})
    p.reload()
    expect(p.locator('.kpis strong').first).to_have_text('1')
    p.get_by_role('link', name='Toutes les alertes').click()
    p.get_by_role('link', name='Volume sortant').click()
    expect(p.get_by_text('La règle a mesuré', exact=False)).to_be_visible()
    p.get_by_role('link', name='Journaux Azure', exact=True).click()
    p.get_by_label('Mode de lecture').select_option('live')
    p.get_by_role('button', name='Démarrer le suivi').click()
    expect(p.get_by_role('heading', name='État de la collecte')).to_be_visible()
    # Une seconde requête atteste que le suivi se rafraîchit sans intervention.
    with p.expect_response(lambda r: '/api/azure/live?' in r.url, timeout=25000) as refreshed:
        pass
    assert refreshed.value.ok
    p.get_by_role('button', name='Arrêter le suivi').click()


def verify_lab_sample(p):
    """Vérification optionnelle du PT1H fourni et de sa copie dans le dossier de suivi."""
    root = DOCS.parents[1]
    p.goto(BASE + '/azure')
    p.get_by_label('CIDR du laboratoire').fill('10.20.1.4/32')
    p.get_by_label('MAC de l’interface').fill('7C:1E:52:8D:EB:C4')
    p.get_by_label('Export VNet Flow Logs').set_input_files(root / 'PT1H.json')
    p.get_by_role('button', name='Analyser le fichier').click()
    expect(p.locator('.source-strip')).to_contain_text('PT1H.json')
    expect(p.get_by_text('28 observations retenues', exact=False)).to_be_visible()
    expect(p.get_by_role('cell', name='Scan de ports')).to_be_visible()
    with p.expect_download() as manual:
        p.get_by_role('button', name='Exporter JSON').click()
    result = json.loads(manual.value.path().read_text())['alerts']
    assert [a['value'] for a in result] == [20, 84117585]
    p.get_by_role('link', name='Voir le tableau de bord').click()
    expect(p.locator('.kpis strong').first).to_have_text('28')
    expect(p.locator('.kpis strong').nth(1)).to_have_text('2')
    expect(p.get_by_role('heading', name='Flux observés')).to_be_visible()
    assert p.get_by_role('heading', name='Flux observés').locator('xpath=ancestor::section[1]').locator('tbody tr').count() == 28
    p.get_by_role('link', name='Journaux Azure', exact=True).click()
    p.get_by_label('Mode de lecture').select_option('live')
    p.get_by_role('button', name='Démarrer le suivi').click()
    expect(p.get_by_role('cell', name='Volume sortant')).to_be_visible()
    with p.expect_download() as live:
        p.get_by_role('button', name='Exporter JSON').click()
    assert json.loads(live.value.path().read_text())['alerts'] == result
    p.get_by_role('button', name='Arrêter le suivi').click()


def verify_default_dashboard(browser):
    page = browser.new_page()
    if os.environ.get('SOC_TEST_LAB') == '1':
        page.goto(BASE)
        expect(page.locator('.source-strip')).to_contain_text('data/azure_live')
        expect(page.locator('.kpis strong').nth(0)).to_have_text('28')
        expect(page.locator('.kpis strong').nth(1)).to_have_text('2')
        expect(page.get_by_role('link', name='Scan de ports')).to_be_visible()
    endpoint = '**/api/azure/live?*'
    empty = dict(alerts=[], observations=[], windows=[], diagnostics=[], issues=[], files=0,
                 retained=0, latest=None, checked='2026-01-01T00:00:00Z')
    page.route(endpoint, lambda route: route.fulfill(json=empty))
    page.goto(BASE)
    expect(page.locator('.kpis strong')).to_have_text(['0', '0', '0 Mo', '0'])
    expect(page.get_by_text('En attente d’un export Azure.', exact=False)).to_be_visible()
    page.unroute(endpoint)
    page.route(endpoint, lambda route: route.fulfill(status=503, json={'error':'Collecte indisponible'}))
    page.reload()
    expect(page.get_by_role('alert')).to_contain_text('Collecte indisponible')
    expect(page.locator('.kpis')).to_have_count(0)
    page.close()


def verify():
    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path='/usr/bin/chromium', args=['--no-sandbox'])
        verify_default_dashboard(browser)
        p = browser.new_page(viewport={'width': 1440, 'height': 1000}, color_scheme='dark',
                             reduced_motion='reduce')
        errors = []
        p.on('pageerror', lambda error: errors.append(str(error)))
        p.goto(BASE+'/demo/', wait_until='networkidle')
        expect(p.get_by_role('heading', name='Activité des détections')).to_be_visible()
        p.keyboard.press('Tab')
        expect(p.get_by_role('link',name='Aller au contenu')).to_be_focused()
        p.keyboard.press('Enter')
        assert p.locator('.panel').first.evaluate('e => getComputedStyle(e).backgroundColor') == 'rgb(255, 255, 255)'
        crit = p.locator('.severitylinks a').filter(has_text='Critique')
        count = int(crit.locator('b').inner_text())
        crit.click()
        expect(p.get_by_text(f'{count} alertes dans la sélection filtrée')).to_be_visible()
        p.locator('.alert-title').first.click()
        detail_url = p.url
        expect(p.get_by_text('Pourquoi cette alerte ?')).to_be_visible()
        p.get_by_text('Événements JSON et payload').click()
        expect(p.locator('pre')).to_be_visible()
        assert p.locator('pre').evaluate("e => getComputedStyle(e).backgroundColor") == 'rgb(246, 246, 251)'
        p.get_by_label('Décision', exact=True).select_option('Faux positif')
        p.get_by_label('Justification').fill('Revue du scénario synthétique')
        p.get_by_role('button', name='Appliquer à 1').click()
        expect(p.locator('.fact b')).to_have_text('Faux positif')
        p.reload()
        expect(p.locator('.fact b')).to_have_text('Faux positif')
        p.get_by_role('link', name='Retour à la liste').click()
        expect(p.get_by_text(f'{count-1} alertes dans la sélection filtrée')).to_be_visible()
        p.get_by_role('link', name='Paramètres et audit').click()
        expect(p.get_by_role('cell', name='Faux positif')).to_be_visible()
        p.goto(detail_url)
        assert not p.get_by_role('combobox',name='Tenant').count()
        assert not p.get_by_role('combobox',name='Rôle de démonstration').count()
        p.get_by_role('link',name='Intégrations', exact=True).click()
        p.get_by_role('button',name='Tester la connexion').first.click()
        expect(p.get_by_role('status')).to_be_visible()
        with p.expect_download():
            p.get_by_role('button',name='Exporter', exact=True).click()
        p.get_by_role('link',name='Ressources Azure').click()
        expect(p.get_by_role('heading',name='Carte des communications')).to_be_visible()
        p.goto(detail_url)
        p.get_by_label('Décision', exact=True).select_option('Créer un dossier')
        p.get_by_label('Justification').fill('Rapprochement de preuves synthétiques')
        p.get_by_role('button', name='Appliquer à 1').click()
        p.get_by_text('Ouvrir DOS-1').click()
        expect(p.get_by_text('Rapprochement de preuves synthétiques',exact=False).first).to_be_visible()
        p.get_by_role('button',name='Simuler le playbook').dblclick()
        expect(p.get_by_text('RUN-1',exact=False)).to_be_visible()
        assert not p.get_by_text('RUN-2',exact=False).count()
        p.goto(BASE+'/demo/alertes?period=168&page=2&sort=Occurrences')
        previous=p.url
        p.locator('.alert-title').first.click()
        p.go_back()
        assert p.url==previous
        p.evaluate('localStorage.clear()')
        p.goto(BASE+'/demo/alertes?period=24&severity=Critique')
        p.locator('tbody input[type=checkbox]').first.check()
        expected_rows = int(p.locator('tbody tr').first.locator('td').last.inner_text())
        with p.expect_download() as selected_file:
            p.get_by_role('button',name='Exporter',exact=True).click()
        selected_events = [json.loads(row) for row in selected_file.value.path().read_text().splitlines()]
        assert len(selected_events)==expected_rows
        p.get_by_role('link',name='Intégrations',exact=True).click()
        assert 'severity=Critique' in p.url
        with p.expect_download() as filtered_file:
            p.get_by_role('button',name='Exporter',exact=True).click()
        exported=[json.loads(row) for row in filtered_file.value.path().read_text().splitlines()]
        assert len(exported)>len(selected_events)
        assert all(row['organization']['id']=='laboratoire' and row['rule']['name']=='Communication C2 suspectée' for row in exported)
        verify_azure(p)
        if os.environ.get("SOC_TEST_LAB") == "1":
            verify_lab_sample(p)
        p.set_viewport_size({'width':390,'height':844})
        for path in ['/', '/alertes', '/alertes/SOC-840', '/ressources', '/regles',
                     '/integrations','/parametres','/azure']:
            p.goto(BASE + path, wait_until='networkidle')
            assert p.evaluate('document.documentElement.scrollWidth <= innerWidth'), path
            if path == '/':
                p.get_by_role('button',name='Navigation').click()
                expect(p.get_by_role('link',name='Intégrations',exact=True)).to_be_visible()
        assert not errors, errors
        browser.close()
        print('Parcours SOC, import Azure, exports, suivi périodique et huit routes mobiles vérifiés.')


if __name__ == '__main__':
    verify()
