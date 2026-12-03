"""태블릿 터치 점검: 실제 터치 입력(CDP Input.dispatchTouchEvent, 여러 손가락)으로 이동·점프·대화 등을 시험한다."""
import sys, math, pathlib
from playwright.sync_api import sync_playwright

URL = pathlib.Path('/home/claude/robot-principal/dist/index.html').resolve().as_uri()
DEVICES = [
    ('아이패드 가로 1024x768', 1024, 768, 2),
    ('아이패드 세로 768x1024', 768, 1024, 2),
    ('갤럭시탭 가로 1280x800', 1280, 800, 1.5),
    ('갤럭시탭 세로 800x1280', 800, 1280, 1.5),
    ('아이패드 프로 가로 1366x1024', 1366, 1024, 2),
    ('작은 태블릿 가로 1180x820', 1180, 820, 2),
]
if len(sys.argv) > 1:
    DEVICES = [d for d in DEVICES if sys.argv[1] in d[0]]


def run(dev):
    name, w, h, dpr = dev
    res = []
    ok = lambda label, cond, extra='': res.append(('✅' if cond else '❌') + f' {label}' + (f'  ({extra})' if extra else ''))
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path='/usr/bin/google-chrome')
        ctx = b.new_context(viewport={'width': w, 'height': h}, device_scale_factor=dpr, has_touch=True, is_mobile=True)
        pg = ctx.new_page()
        errs = []
        pg.on('pageerror', lambda e: errs.append(str(e)))
        cdp = ctx.new_cdp_session(pg)

        active = {}
        def touch(kind, pts):
            # CDP: touchStart/Move = 누르고 있는 모든 손가락, touchEnd/Cancel = 뗄 손가락 (비우면 전부 뗀다)
            if kind == 'touchCancel':
                cdp.send('Input.dispatchTouchEvent', {'type': 'touchCancel', 'touchPoints': []}); active.clear(); return
            if kind == 'touchEnd' and not pts:
                pts = [(i, x, y) for i, (x, y) in active.items()]
                if not pts: return
            cdp.send('Input.dispatchTouchEvent', {'type': kind, 'touchPoints': [{'x': x, 'y': y, 'id': i, 'radiusX': 8, 'radiusY': 8, 'force': 1} for (i, x, y) in pts]})
            if kind in ('touchEnd', 'touchCancel'):
                for (i, x, y) in pts: active.pop(i, None)
            else:
                for (i, x, y) in pts: active[i] = (x, y)

        def center(sel):
            # 화면(실제) 좌표로 요소 가운데
            return pg.evaluate(f"""() => {{ const el = document.querySelector('{sel}'); const r = el.getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2, r.width, r.height]; }}""")

        def local_to_screen(lx, ly):
            return pg.evaluate(f"Util.Orient.forced ? [innerWidth - ({ly}), {lx}] : [{lx}, {ly}]")

        def tap(sel, hold=60):
            x, y, *_ = center(sel)
            touch('touchStart', [(1, x, y)]); pg.wait_for_timeout(hold); touch('touchEnd', [])

        pos = lambda: pg.evaluate('[Game.player.x, Game.player.y, Game.player.z]')

        pg.goto(URL); pg.wait_for_timeout(1000)
        # 시작하기 → 입장 (모두 터치로)
        tap('#btnStart'); pg.wait_for_timeout(400)
        tap('#gradeSeg button[data-g="4"]'); pg.select_option('#inClass', '2'); pg.select_option('#inNum', '5')
        tap('#modeSeg button[data-m="m30"]'); tap('#startForm button[type=submit]'); pg.wait_for_timeout(900)
        ok('입장 화면 → 캐릭터 확인 창 (터치)', pg.is_visible('#charOk'))
        tap('#charOk'); pg.wait_for_timeout(1500)
        for _ in range(10):
            if pg.is_visible('#dialog'):
                tap('#dialog'); pg.wait_for_timeout(300)
        ok('대화창을 터치로 넘기기', not pg.is_visible('#dialog'))
        forced = pg.evaluate('Util.Orient.forced')
        ok('조작 버튼 보임 (조이스틱·점프·대화)', all(pg.is_visible(s) for s in ('#joystick', '#btnJump', '#btnTalk')), '세로라서 화면을 돌려 표시' if forced else '가로')

        # 넓은 운동장으로
        pg.evaluate("() => Game._teleport('outdoor', 30, 48)"); pg.wait_for_timeout(600)
        jx, jy, jw, jh = center('#joystick')
        # 조이스틱 8방향 (돌린 화면 기준 방향을 실제 화면 좌표로 바꿔서 밀기)
        dirs = [('→', 1, 0), ('↘', .7, .7), ('↓', 0, 1), ('↙', -.7, .7), ('←', -1, 0), ('↖', -.7, -.7), ('↑', 0, -1), ('↗', .7, -.7)]
        good = 0
        detail = []
        for label, dx, dy in dirs:
            pg.evaluate("() => Game._teleport('outdoor', 30, 48)"); pg.wait_for_timeout(250)
            p0 = pos()
            lc = pg.evaluate("(() => { const r = Util.localRect(document.getElementById('joystick')); return [r.left + r.width / 2, r.top + r.height / 2, r.width]; })()")
            sx0, sy0 = local_to_screen(lc[0], lc[1])
            sx1, sy1 = local_to_screen(lc[0] + dx * lc[2] * 0.4, lc[1] + dy * lc[2] * 0.4)
            touch('touchStart', [(1, sx0, sy0)])
            for k in range(1, 6):
                touch('touchMove', [(1, sx0 + (sx1 - sx0) * k / 5, sy0 + (sy1 - sy0) * k / 5)])
                pg.wait_for_timeout(16)
            pg.wait_for_timeout(450)
            touch('touchEnd', [])
            pg.wait_for_timeout(120)
            p1 = pos()
            mx, my = p1[0] - p0[0], p1[1] - p0[1]
            ang_ok = (mx * dx + my * dy) > 0.8 * math.hypot(mx, my) * math.hypot(dx, dy) and math.hypot(mx, my) > 10
            good += ang_ok
            detail.append(f"{label}{'○' if ang_ok else '×'}")
        ok('조이스틱 8방향 이동', good == 8, ' '.join(detail))

        # 손을 떼면 멈추는지
        pg.evaluate("() => Game._teleport('outdoor', 30, 48)"); pg.wait_for_timeout(250)
        p0 = pos(); pg.wait_for_timeout(400); p1 = pos()
        ok('손을 떼면 멈춤', abs(p1[0] - p0[0]) < 0.5 and abs(p1[1] - p0[1]) < 0.5)

        # 조이스틱 밖으로 끌고 나가도 계속 이동, 밖에서 떼도 멈춤
        lc = pg.evaluate("(() => { const r = Util.localRect(document.getElementById('joystick')); return [r.left + r.width / 2, r.top + r.height / 2, r.width]; })()")
        sx0, sy0 = local_to_screen(lc[0], lc[1]); sx1, sy1 = local_to_screen(lc[0] + lc[2] * 1.6, lc[1])
        p0 = pos(); touch('touchStart', [(1, sx0, sy0)]); touch('touchMove', [(1, sx1, sy1)]); pg.wait_for_timeout(500)
        p1 = pos(); touch('touchEnd', []); pg.wait_for_timeout(150); p2 = pos(); pg.wait_for_timeout(300); p3 = pos()
        ok('조이스틱 밖으로 끌어도 계속 이동', p1[0] - p0[0] > 10, f'{p1[0]-p0[0]:+.0f}')
        ok('밖에서 손 떼도 멈춤', abs(p3[0] - p2[0]) < 0.5)

        # 점프
        pg.wait_for_timeout(300)
        tap('#btnJump'); pg.wait_for_timeout(120)
        z1 = pos()[2]; pg.wait_for_timeout(900); z2 = pos()[2]
        ok('점프 버튼', z1 > 2 and z2 == 0, f'높이 {z1:.0f} → 착지 {z2:.0f}')
        # 이단 점프(공중에서 한 번 더)
        tap('#btnJump'); pg.wait_for_timeout(180); tap('#btnJump'); pg.wait_for_timeout(60)
        spin = pg.evaluate('Game.player.spinUsed')
        pg.wait_for_timeout(1200)
        ok('공중에서 한 번 더 누르면 한 바퀴', bool(spin))
        # 이동하면서 점프 (두 손가락)
        pg.evaluate("() => Game._teleport('outdoor', 30, 48)"); pg.wait_for_timeout(300)
        lc = pg.evaluate("(() => { const r = Util.localRect(document.getElementById('joystick')); return [r.left + r.width / 2, r.top + r.height / 2, r.width]; })()")
        sx0, sy0 = local_to_screen(lc[0], lc[1]); sx1, sy1 = local_to_screen(lc[0] - lc[2] * 0.4, lc[1])
        bx, by, *_ = center('#btnJump')
        p0 = pos()
        touch('touchStart', [(1, sx0, sy0)]); touch('touchMove', [(1, sx1, sy1)]); pg.wait_for_timeout(200)
        touch('touchStart', [(1, sx1, sy1), (2, bx, by)]); pg.wait_for_timeout(80)
        zmid = pos()[2]
        touch('touchEnd', [(2, bx, by)]); pg.wait_for_timeout(400)
        p1 = pos()
        touch('touchEnd', [(1, sx1, sy1)]); pg.wait_for_timeout(900)
        ok('걸으면서 점프 (두 손가락)', zmid > 1 and p1[0] - p0[0] < -15, f'높이 {zmid:.0f}, 이동 {p1[0]-p0[0]:+.0f}')
        # 점프 손가락만 떼도 조이스틱은 계속
        pg.evaluate("() => Game._teleport('outdoor', 30, 48)"); pg.wait_for_timeout(300)
        p0 = pos()
        touch('touchStart', [(1, sx0, sy0)]); touch('touchMove', [(1, sx1, sy1)]); pg.wait_for_timeout(150)
        touch('touchStart', [(1, sx1, sy1), (2, bx, by)]); pg.wait_for_timeout(60)
        touch('touchEnd', [(2, bx, by)]); pg.wait_for_timeout(500)
        p1 = pos(); touch('touchEnd', [(1, sx1, sy1)]); pg.wait_for_timeout(300)
        ok('점프 손가락만 떼도 계속 걸음', p1[0] - p0[0] < -25, f'{p1[0]-p0[0]:+.0f}')
        # 두 번째 손가락이 조이스틱에 닿아도 첫 손가락 방향 유지
        pg.evaluate("() => Game._teleport('outdoor', 30, 48)"); pg.wait_for_timeout(300)
        p0 = pos()
        sx2, sy2 = local_to_screen(lc[0] + lc[2] * 0.4, lc[1])
        touch('touchStart', [(1, sx0, sy0)]); touch('touchMove', [(1, sx1, sy1)]); pg.wait_for_timeout(150)
        touch('touchStart', [(1, sx1, sy1), (2, sx2, sy2)]); touch('touchMove', [(1, sx1, sy1), (2, sx2 + 1, sy2)]); pg.wait_for_timeout(400)
        p1 = pos(); touch('touchEnd', [(1, sx1, sy1), (2, sx2 + 1, sy2)]); pg.wait_for_timeout(300)
        ok('조이스틱에 두 번째 손가락이 닿아도 원래 방향 유지', p1[0] - p0[0] < -10, f'{p1[0]-p0[0]:+.0f}')

        # 벽에 부딪히면 멈춤 (건물 안 복도 끝)
        pg.evaluate("() => Game._teleport('b0', 2, 5)"); pg.wait_for_timeout(700)
        lc = pg.evaluate("(() => { const r = Util.localRect(document.getElementById('joystick')); return [r.left + r.width / 2, r.top + r.height / 2, r.width]; })()")
        sx0, sy0 = local_to_screen(lc[0], lc[1]); sx1, sy1 = local_to_screen(lc[0] - lc[2] * 0.4, lc[1])
        touch('touchStart', [(1, sx0, sy0)]); touch('touchMove', [(1, sx1, sy1)]); pg.wait_for_timeout(1500)
        pA = pos(); pg.wait_for_timeout(300); pB = pos(); touch('touchEnd', [])
        ok('벽에 막히면 더 못 감', abs(pB[0] - pA[0]) < 0.5, f'x {pA[0]:.0f}→{pB[0]:.0f}')

        # 대화 버튼: 가장 가까운 사람 앞으로 가서 대화
        pg.evaluate("""() => { const m = Game.map; const n = (m.npcs || Game.npcs || []).find ? null : null; }""")
        npc = pg.evaluate("""() => { const all = (Game.npcsAll && Game.npcsAll[Game.map.id]) || []; const n = all.find(x => x.role === 'teacher' || x.role === 'mission' || x.role === 'friend'); return n ? [n.x / 16, n.y / 16, n.name] : null; }""")
        if npc:
            pg.evaluate(f"() => Game._teleport(Game.map.id, {int(npc[0])}, {int(npc[1]) + 1})"); pg.wait_for_timeout(500)
            # 위를 보도록 살짝 밀기
            lc = pg.evaluate("(() => { const r = Util.localRect(document.getElementById('joystick')); return [r.left + r.width / 2, r.top + r.height / 2, r.width]; })()")
            sx0, sy0 = local_to_screen(lc[0], lc[1]); sx1, sy1 = local_to_screen(lc[0], lc[1] - lc[2] * 0.3)
            touch('touchStart', [(1, sx0, sy0)]); touch('touchMove', [(1, sx1, sy1)]); pg.wait_for_timeout(90); touch('touchEnd', [])
            pg.wait_for_timeout(200)
            tap('#btnTalk'); pg.wait_for_timeout(600)
            talked = pg.is_visible('#dialog') or pg.evaluate('UI.modalOpen()')
            ok('대화 버튼으로 사람과 대화', talked, npc[2])
            for _ in range(12):
                if pg.is_visible('#dialog'): tap('#dialog'); pg.wait_for_timeout(250)
                elif pg.evaluate('UI.modalOpen()'): pg.evaluate('UI.closeAll()'); pg.wait_for_timeout(300)
        # 화면 끌기: 페이지가 밀리거나 확대되지 않는지
        sc0 = pg.evaluate('[scrollX, scrollY, visualViewport.scale]')
        touch('touchStart', [(1, w * 0.5, h * 0.4)]);
        for k in range(8): touch('touchMove', [(1, w * 0.5, h * 0.4 - k * 25)]); pg.wait_for_timeout(16)
        touch('touchEnd', []); pg.wait_for_timeout(300)
        touch('touchStart', [(1, w * 0.45, h * 0.5), (2, w * 0.55, h * 0.5)])
        for k in range(8): touch('touchMove', [(1, w * 0.45 - k * 10, h * 0.5), (2, w * 0.55 + k * 10, h * 0.5)]); pg.wait_for_timeout(16)
        touch('touchEnd', []); pg.wait_for_timeout(300)
        sc1 = pg.evaluate('[scrollX, scrollY, visualViewport.scale]')
        ok('화면을 끌거나 두 손가락으로 벌려도 페이지가 밀리거나 확대되지 않음', sc0 == sc1, f'{sc1}')
        # 도감·미니맵 버튼 (터치)
        tap('#btnDex'); pg.wait_for_timeout(500)
        ok('도감 버튼 (터치)', pg.is_visible('#dexClose'))
        tap('#dexClose'); pg.wait_for_timeout(400)
        ok('도감 닫기 (터치)', not pg.is_visible('#dexClose'))
        z0 = pg.evaluate("Game.zoomInfo ? Game.zoomInfo().label : document.querySelector('#mapPanel') && document.querySelector('#mapPanel').innerText")
        if pg.query_selector('#mapZoomIn') and pg.is_visible('#mapZoomIn'):
            tap('#mapZoomIn'); pg.wait_for_timeout(300)
            z1 = pg.evaluate("Game.zoomInfo ? Game.zoomInfo().label : ''")
            ok('미니맵 + 버튼 (터치)', z1 != z0, f'{z0} → {z1}')
            tap('#mapZoomOut'); pg.wait_for_timeout(300)
        # 앱 전환(화면 꺼짐) 중에 조이스틱을 잡고 있었을 때
        lc = pg.evaluate("(() => { const r = Util.localRect(document.getElementById('joystick')); return [r.left + r.width / 2, r.top + r.height / 2, r.width]; })()")
        sx0, sy0 = local_to_screen(lc[0], lc[1]); sx1, sy1 = local_to_screen(lc[0] + lc[2] * 0.4, lc[1])
        pg.evaluate("() => Game._teleport('outdoor', 30, 48)"); pg.wait_for_timeout(500)
        touch('touchStart', [(1, sx0, sy0)]); touch('touchMove', [(1, sx1, sy1)]); pg.wait_for_timeout(200)
        touch('touchCancel', [])
        p0 = pos(); pg.wait_for_timeout(400); p1 = pos()
        ok('터치가 취소되면(전화·알림 등) 멈춤', abs(p1[0] - p0[0]) < 0.5)
        touch('touchStart', [(1, sx0, sy0)]); touch('touchMove', [(1, sx1, sy1)]); pg.wait_for_timeout(200)
        pg.evaluate("window.dispatchEvent(new Event('blur')); Object.defineProperty(document, 'hidden', {value: true, configurable: true}); document.dispatchEvent(new Event('visibilitychange'))")
        p0 = pos(); pg.wait_for_timeout(400); p1 = pos()
        pg.evaluate("Object.defineProperty(document, 'hidden', {value: false, configurable: true})")
        ok('다른 앱으로 넘어가면 조이스틱 풀림', abs(p1[0] - p0[0]) < 0.5, f'{p1[0]-p0[0]:+.0f}')
        touch('touchEnd', [])
        ok('오류 없음', not errs, '; '.join(errs[:2]))
        pg.screenshot(path=f"/tmp/tab_{w}x{h}.png")
        b.close()
    return res


for d in DEVICES:
    print('==', d[0])
    for line in run(d):
        print('  ' + line)
