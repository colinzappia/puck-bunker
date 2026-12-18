"""Run from repository root with Playwright and Chromium. All HTTP is stubbed."""
from pathlib import Path
from playwright.sync_api import sync_playwright
import shutil

def run(browser):
    page=browser.new_page(viewport={"width":390,"height":844})
    errors=[]
    page.on("pageerror",lambda e: errors.append(str(e)))
    records=[dict(player_id=str(i),display_name=f"Fixture {i}",team_name="<i>Test</i>",
                  league="ohl" if i<500 else "khl",source_season_id="1",position="C",
                  games_played=2,goals=1,assists=0,shots=None) for i in range(501)]
    records[-1].update(games_played=None,goals=None,assists=None)
    mode="ok"
    def serve(route):
        url=route.request.url
        if '/api/prospect-directory' in url:
            assert route.request.headers['authorization']=='Bearer test'
            if mode=='denied':
                return route.fulfill(status=403,json=dict(error="Access denied"))
            if mode=='logout':
                page.evaluate("authChanged('SIGNED_OUT',null)")
                return route.abort()
            offset=int(url.split('offset=')[1])
            return route.fulfill(json=dict(rows=records[offset:offset+500],hasMore=offset==0))
        if 'supabase-js' in url:
            return route.fulfill(content_type='application/javascript',body="""
            window.supabase={createClient:()=>({auth:{onAuthStateChange:fn=>window.authChanged=fn,getSession:async()=>({data:{
              session:location.search?{user:{id:'test-user'},access_token:'test'}:null}})}})}""")
        if 'prospect-directory.html' in url:
            return route.fulfill(path='prospect-directory.html',content_type='text/html')
        route.abort()
    page.route('**/*',serve)
    url="https://test.invalid/prospect-directory.html"
    page.goto(url)
    page.wait_for_selector('#sourceStatus:text("Sign in")')
    assert page.locator('#rows a').count()==0
    page.goto(url+'?test')
    page.wait_for_selector('#count:text("501 private records")')
    page.select_option('#league','KHL')
    assert page.locator('#rows a').count()==1
    page.click('#rows a')
    page.select_option('#profile select',index=1)
    assert page.locator('#profile tr').filter(has_text='PPG').locator('td').all_text_contents()==['—','0.50']
    assert page.locator('#profile i').count()==0
    assert page.locator('#profile tr').filter(has_text='Shooting percentage').locator('td').all_text_contents()==['—','—']
    page.reload()
    page.wait_for_selector('#profile h2:text("Fixture 500")')
    assert page.locator('#profile select').input_value()
    page.click('#profile a')
    assert not page.is_visible('#profile')
    page.click('#rows a >> nth=0')
    page.evaluate("authChanged('SIGNED_OUT',null)")
    assert not page.locator('#profile').text_content()
    assert page.locator('#rows a').count()==0
    assert page.locator('#league option').count()==4
    page.click('#loadPrivate')
    page.wait_for_selector('#profile h2')
    mode='denied'
    page.click('#loadPrivate')
    page.wait_for_selector('#sourceStatus:text("Access denied")')
    assert page.locator('#rows a').count()==0
    assert not page.locator('#profile').text_content()
    mode='logout'
    page.click('#loadPrivate')
    page.wait_for_selector('#sourceStatus:text("Sign in")')
    assert page.locator('#rows a').count()==0
    assert not errors,errors

with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=shutil.which('chromium'))
    run(browser)
    browser.close()
