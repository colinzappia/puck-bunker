from playwright.sync_api import sync_playwright

with sync_playwright() as pw:
    b = pw.chromium.launch(executable_path="/usr/bin/chromium")
    for allowed in [False, True]:
        p = b.new_page()

        def respond(route):
            url = route.request.url
            if "supabase-js" in url:
                return route.fulfill(
                    content_type="application/javascript",
                    body="""window.supabase={createClient:()=>({auth:{getSession:async()=>({data:{session:{user:{id:'test'},access_token:'fake'}}})}})}""",
                )
            if url.startswith("https://test.local/studio"):
                return route.fulfill(path="studio-editor.html", content_type="text/html")
            if url.endswith("/api/studio-analyze"):
                return route.fulfill(
                    status=200 if allowed else 403,
                    json={"admin": allowed, "drafts": False},
                )
            route.fulfill(status=404, body="")

        p.route("**/*", respond)
        with p.expect_response("**/api/studio-analyze"):
            p.goto("https://test.local/studio?engine=v2")
        if allowed:
            p.wait_for_function(
                'document.querySelector("#engineState").textContent.includes("Local review")'
            )
            assert (
                p.is_visible("#engineImport")
                and not p.is_visible("#engineDraft")
                and not p.is_visible("#engineStart")
            )
        else:
            assert not p.is_visible("#enginePanel")
        p.close()
    b.close()
