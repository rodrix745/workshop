#!/usr/bin/env python3
"""
Generador del archivo BPMN 2.0 corregido para FINLEARN (Workshop 2 - Part 2).

Produce FINLEARN_corrected.bpmn con 6 procesos, cada uno una correccion del
diagrama equivalente del Workshop_2_Part_2:

  01 - Account access and registration
  02 - Password recovery
  03 - Learning and gamification
  04 - Budget planning and AI explanation
  05 - 30-day financial simulation
  06 - Platform administration

El modelo logico (nodos + flujos) se define SIN coordenadas; un layout en capas
automatico (estilo Sugiyama simplificado) calcula posiciones limpias, con
espaciado uniforme y sin solapamientos, y emite BPMNDI por proceso para que se
vea bien al importar en Bizagi / Camunda / bpmn.io.

BPMN correcto:
  - startEvent / endEvent tipados
  - userTask / serviceTask / scriptTask / sendTask segun su naturaleza real
  - exclusiveGateway SIEMPRE emparejado (split con su merge) para los bucles
  - sequenceFlow con condicion nombrada en las ramas del gateway
"""

import xml.sax.saxutils as sx
from collections import defaultdict, deque


# ---------------- modelo logico ----------------

class Proc:
    def __init__(self, pid, name):
        self.pid = pid
        self.name = name
        self.nodes = {}    # id -> (kind, name)
        self.order = []    # orden de declaracion
        self.flows = []    # (id, src, tgt, label)

    def node(self, nid, kind, name=""):
        self.nodes[nid] = (kind, name)
        self.order.append(nid)
        return nid

    def flow(self, fid, src, tgt, label=""):
        self.flows.append((fid, src, tgt, label))
        return fid


def esc(s):
    return sx.escape(s or "")


# tamanos
def size_of(kind):
    if kind in ("start", "end"):
        return 36, 36
    if kind == "gateway":
        return 50, 50
    return 160, 80  # tareas


KIND_TAG = {
    "start": "startEvent",
    "end": "endEvent",
    "user": "userTask",
    "service": "serviceTask",
    "script": "scriptTask",
    "send": "sendTask",
    "task": "task",
    "gateway": "exclusiveGateway",
}


# ---------------- layout en capas ----------------

def compute_layout(p):
    """Asigna rank (capa vertical) y columna a cada nodo. Devuelve dict id->(x,y,w,h)."""
    succ = defaultdict(list)
    pred = defaultdict(list)
    for fid, s, t, lab in p.flows:
        succ[s].append(t)
        pred[t].append(s)

    start = next(n for n in p.order if p.nodes[n][0] == "start")

    # rank por BFS de camino mas largo (ignora back-edges detectados en DFS)
    # 1) detectar back-edges con DFS para que los bucles no rompan el ranking
    color = {}
    back = set()
    def dfs(u):
        color[u] = 1
        for v in succ[u]:
            c = color.get(v, 0)
            if c == 0:
                dfs(v)
            elif c == 1:
                back.add((u, v))
        color[u] = 2
    dfs(start)
    for n in p.order:
        if n not in color:
            dfs(n)

    fwd = defaultdict(list)
    fpred = defaultdict(list)
    for fid, s, t, lab in p.flows:
        if (s, t) in back:
            continue
        fwd[s].append(t)
        fpred[t].append(s)

    # rank = camino mas largo desde el start (orden topologico)
    rank = {n: 0 for n in p.order}
    indeg = {n: len(fpred[n]) for n in p.order}
    q = deque([n for n in p.order if indeg[n] == 0])
    topo = []
    while q:
        u = q.popleft()
        topo.append(u)
        for v in fwd[u]:
            rank[v] = max(rank[v], rank[u] + 1)
            indeg[v] -= 1
            if indeg[v] == 0:
                q.append(v)

    # agrupar por rank
    layers = defaultdict(list)
    for n in topo:
        layers[rank[n]].append(n)
    for n in p.order:
        if n not in topo:  # por si quedo alguno
            layers[rank[n]].append(n)

    # ordenar nodos dentro de cada capa por el baricentro de sus predecesores
    # (varias pasadas para reducir cruces)
    order_in_layer = {r: list(ns) for r, ns in layers.items()}
    maxr = max(layers)
    pos_in_layer = {}
    for r in range(maxr + 1):
        for i, n in enumerate(order_in_layer.get(r, [])):
            pos_in_layer[n] = i
    for _ in range(4):
        for r in range(1, maxr + 1):
            ns = order_in_layer.get(r, [])
            def bary(n):
                ps = [pos_in_layer[x] for x in fpred[n] if x in pos_in_layer]
                return sum(ps) / len(ps) if ps else pos_in_layer.get(n, 0)
            ns.sort(key=bary)
            for i, n in enumerate(ns):
                pos_in_layer[n] = i
        for r in range(maxr - 1, -1, -1):
            ns = order_in_layer.get(r, [])
            def bary2(n):
                ss = [pos_in_layer[x] for x in fwd[n] if x in pos_in_layer]
                return sum(ss) / len(ss) if ss else pos_in_layer.get(n, 0)
            ns.sort(key=bary2)
            for i, n in enumerate(ns):
                pos_in_layer[n] = i

    # coordenadas
    V_GAP = 150          # separacion vertical entre capas (centro a centro de fila)
    COL_W = 230          # ancho de columna
    TOP = 60
    LEFT = 80

    # numero maximo de columnas en cualquier capa -> para centrar
    max_cols = max(len(ns) for ns in order_in_layer.values())
    layout = {}
    row_y = TOP
    for r in range(maxr + 1):
        ns = order_in_layer.get(r, [])
        # altura de fila = max altura de nodo en la capa
        row_h = max(size_of(p.nodes[n][0])[1] for n in ns) if ns else 80
        ncols = len(ns)
        # centrar la capa respecto al ancho total
        total_w = ncols * COL_W
        start_x = LEFT + (max_cols * COL_W - total_w) / 2
        for i, n in enumerate(ns):
            w, h = size_of(p.nodes[n][0])
            cell_cx = start_x + i * COL_W + COL_W / 2
            x = cell_cx - w / 2
            y = row_y + (row_h - h) / 2
            layout[n] = (x, y, w, h)
        row_y += row_h + V_GAP
    return layout, back


def route(layout, s, t, is_back):
    """Waypoints ortogonales simples entre dos nodos."""
    sx0, sy0, sw, sh = layout[s]
    tx0, ty0, tw, th = layout[t]
    scx, scy = sx0 + sw / 2, sy0 + sh / 2
    tcx, tcy = tx0 + tw / 2, ty0 + th / 2

    if is_back or ty0 + th <= sy0:
        # flujo hacia arriba (bucle): salir por un lado, subir, entrar por el lado
        # elegir lado izquierdo si el destino esta a la izquierda o encima
        side = -1 if tcx <= scx else 1
        ox = sx0 if side < 0 else sx0 + sw
        tx = tx0 if side < 0 else tx0 + tw
        off = 60 * side
        return [(ox, scy), (ox + off, scy), (ox + off, tcy), (tx, tcy)]

    # flujo hacia abajo
    if abs(scx - tcx) < 2:
        return [(scx, sy0 + sh), (tcx, ty0)]
    midy = (sy0 + sh + ty0) / 2
    return [(scx, sy0 + sh), (scx, midy), (tcx, midy), (tcx, ty0)]


# ---------------- emision XML ----------------

def emit(p, dx_off=0, dy_off=0, plane_el=None):
    """Devuelve (process_xml, diagram_or_shapes_xml, (minx,miny,maxx,maxy)).

    Si plane_el es None se emite un BPMNDiagram+BPMNPlane completo.
    Si plane_el se da (id del elemento del plano, p.ej. una Collaboration),
    se emiten SOLO las shapes/edges desplazadas (dx_off, dy_off) para
    insertarlas dentro de un plano de colaboracion compartido.
    """
    layout, back = compute_layout(p)
    if dx_off or dy_off:
        layout = {k: (x + dx_off, y + dy_off, w, h) for k, (x, y, w, h) in layout.items()}
    inc = defaultdict(list); out = defaultdict(list)
    for fid, s, t, lab in p.flows:
        out[s].append(fid); inc[t].append(fid)

    L = [f'  <bpmn:process id="{p.pid}" name="{esc(p.name)}" isExecutable="false">']
    for nid in p.order:
        kind, name = p.nodes[nid]
        tag = KIND_TAG[kind]
        a = f'id="{nid}"' + (f' name="{esc(name)}"' if name else "")
        inner = ""
        for fid in inc[nid]:
            inner += f'\n      <bpmn:incoming>{fid}</bpmn:incoming>'
        for fid in out[nid]:
            inner += f'\n      <bpmn:outgoing>{fid}</bpmn:outgoing>'
        if inner:
            L.append(f'    <bpmn:{tag} {a}>{inner}\n    </bpmn:{tag}>')
        else:
            L.append(f'    <bpmn:{tag} {a}/>')
    for fid, s, t, lab in p.flows:
        a = f'id="{fid}" sourceRef="{s}" targetRef="{t}"' + (f' name="{esc(lab)}"' if lab else "")
        L.append(f'    <bpmn:sequenceFlow {a}/>')
    L.append('  </bpmn:process>')
    proc_xml = "\n".join(L)

    # bounds del contenido ya desplazado
    xs = [v[0] for v in layout.values()] + [v[0] + v[2] for v in layout.values()]
    ys = [v[1] for v in layout.values()] + [v[1] + v[3] for v in layout.values()]
    bounds = (min(xs), min(ys), max(xs), max(ys))

    shapes = []
    for nid in p.order:
        kind, name = p.nodes[nid]
        x, y, w, h = layout[nid]
        shapes.append(f'      <bpmndi:BPMNShape id="{nid}_di" bpmnElement="{nid}">')
        shapes.append(f'        <dc:Bounds x="{int(x)}" y="{int(y)}" width="{int(w)}" height="{int(h)}"/>')
        if kind in ("start", "end", "gateway") and name:
            shapes.append('        <bpmndi:BPMNLabel>')
            shapes.append(f'          <dc:Bounds x="{int(x)-25}" y="{int(y)+int(h)+5}" width="{int(w)+50}" height="27"/>')
            shapes.append('        </bpmndi:BPMNLabel>')
        shapes.append('      </bpmndi:BPMNShape>')
    for fid, s, t, lab in p.flows:
        pts = route(layout, s, t, (s, t) in back)
        shapes.append(f'      <bpmndi:BPMNEdge id="{fid}_di" bpmnElement="{fid}">')
        for px, py in pts:
            shapes.append(f'        <di:waypoint x="{int(px)}" y="{int(py)}"/>')
        if lab:
            mx, my = pts[len(pts)//2]
            shapes.append('        <bpmndi:BPMNLabel>')
            shapes.append(f'          <dc:Bounds x="{int(mx)+5}" y="{int(my)-22}" width="90" height="20"/>')
            shapes.append('        </bpmndi:BPMNLabel>')
        shapes.append('      </bpmndi:BPMNEdge>')
    shapes_xml = "\n".join(shapes)

    if plane_el is not None:
        # modo colaboracion: solo shapes/edges (el plano lo abre quien llama)
        return proc_xml, shapes_xml, bounds

    D = [f'  <bpmndi:BPMNDiagram id="DI_{p.pid}" name="{esc(p.name)}">',
         f'    <bpmndi:BPMNPlane id="Plane_{p.pid}" bpmnElement="{p.pid}">',
         shapes_xml,
         '    </bpmndi:BPMNPlane>',
         '  </bpmndi:BPMNDiagram>']
    return proc_xml, "\n".join(D), bounds


# ---------------- definicion de los 6 procesos ----------------

def build_procs():
    procs = []

    # ---------- 01 - Account access and registration ----------
    p = Proc("Proc_01", "01 - Account access and registration")
    p.node("s1", "start", "Start")
    p.node("t_choose", "user", "Choose account action")
    p.node("g_regsel", "gateway", "Registration selected?")
    p.node("t_regdetails", "user", "Enter registration details")
    p.node("t_signin", "user", "Enter email + password")
    p.node("g_recheck", "gateway", "")
    p.node("g_retry", "gateway", "")
    p.node("t_validate", "service", "Validate fields + unique email")
    p.node("t_verify", "service", "Verify credentials + active status")
    p.node("g_email", "gateway", "Email available?")
    p.node("g_cred", "gateway", "Valid credentials and active?")
    p.node("t_duperr", "service", "Show duplicate-email error")
    p.node("t_hash", "service", "Hash password + create account")
    p.node("t_sinerr", "service", "Show sign-in error")
    p.node("g_role", "gateway", "Resolve user role")
    p.node("t_correct", "user", "Correct registration details")
    p.node("t_regconf", "service", "Show registration confirmation")
    p.node("t_retrysin", "user", "Retry sign-in")
    p.node("t_learner", "service", "Open learner dashboard")
    p.node("t_admin", "service", "Open admin dashboard")
    p.node("e_reg", "end", "End")
    p.node("e_learner", "end", "End")
    p.node("e_admin", "end", "End")
    p.flow("f01_1", "s1", "t_choose")
    p.flow("f01_2", "t_choose", "g_regsel")
    p.flow("f01_3", "g_regsel", "t_regdetails", "Yes")
    p.flow("f01_4", "g_regsel", "t_signin", "No - sign in")
    p.flow("f01_5", "t_regdetails", "g_recheck")
    p.flow("f01_6", "g_recheck", "t_validate")
    p.flow("f01_7", "t_validate", "g_email")
    p.flow("f01_8", "g_email", "t_duperr", "No")
    p.flow("f01_9", "g_email", "t_hash", "Yes")
    p.flow("f01_10", "t_duperr", "t_correct")
    p.flow("f01_11", "t_correct", "g_recheck", "Recheck")
    p.flow("f01_12", "t_hash", "t_regconf")
    p.flow("f01_13", "t_regconf", "e_reg")
    p.flow("f01_14", "t_signin", "g_retry")
    p.flow("f01_15", "g_retry", "t_verify")
    p.flow("f01_16", "t_verify", "g_cred")
    p.flow("f01_17", "g_cred", "t_sinerr", "No")
    p.flow("f01_18", "g_cred", "g_role", "Yes")
    p.flow("f01_19", "t_sinerr", "t_retrysin")
    p.flow("f01_20", "t_retrysin", "g_retry", "Retry")
    p.flow("f01_21", "g_role", "t_learner", "Learner")
    p.flow("f01_22", "g_role", "t_admin", "Administrator")
    p.flow("f01_23", "t_learner", "e_learner")
    p.flow("f01_24", "t_admin", "e_admin")
    procs.append(p)

    # ---------- 02 - Password recovery ----------
    p = Proc("Proc_02", "02 - Password recovery")
    p.node("s2", "start", "Start")
    p.node("t_req", "user", "Request password recovery")
    p.node("t_priv", "service", "Process request privately")
    p.node("g_match", "gateway", "Matching account exists?")
    p.node("t_token", "service", "Generate expiring one-time token")
    p.node("t_send", "send", "Send reset link by email")
    p.node("g_neutral", "gateway", "")
    p.node("t_confirm", "service", "Show neutral confirmation")
    p.node("t_open", "user", "Open reset link")
    p.node("t_valtok", "service", "Validate token, expiry + usage")
    p.node("g_valid", "gateway", "Valid and unused?")
    p.node("t_invalid", "service", "Show invalid / expired link")
    p.node("t_newpw", "user", "Enter new password")
    p.node("e_inv", "end", "End")
    p.node("t_savepw", "service", "Save password hash + consume token")
    p.node("t_done", "service", "Confirm reset")
    p.node("e_ok", "end", "End")
    p.flow("f02_1", "s2", "t_req")
    p.flow("f02_2", "t_req", "t_priv")
    p.flow("f02_3", "t_priv", "g_match")
    p.flow("f02_4", "g_match", "t_token", "Yes")
    p.flow("f02_5", "t_token", "t_send")
    p.flow("f02_6", "t_send", "g_neutral")
    p.flow("f02_7", "g_match", "g_neutral", "No")
    p.flow("f02_8", "g_neutral", "t_confirm")
    p.flow("f02_9", "t_confirm", "t_open")
    p.flow("f02_10", "t_open", "t_valtok")
    p.flow("f02_11", "t_valtok", "g_valid")
    p.flow("f02_12", "g_valid", "t_invalid", "No")
    p.flow("f02_13", "g_valid", "t_newpw", "Yes")
    p.flow("f02_14", "t_invalid", "e_inv")
    p.flow("f02_15", "t_newpw", "t_savepw")
    p.flow("f02_16", "t_savepw", "t_done")
    p.flow("f02_17", "t_done", "e_ok")
    procs.append(p)

    # ---------- 03 - Learning and gamification ----------
    p = Proc("Proc_03", "03 - Learning and gamification")
    p.node("s3", "start", "Start")
    p.node("t_select", "user", "Select route / level / module")
    p.node("t_load", "service", "Load published content")
    p.node("t_check", "service", "Check publication + prerequisites")
    p.node("g_access", "gateway", "Access allowed?")
    p.node("t_locked", "service", "Show locked lesson + requirements")
    p.node("t_openlesson", "user", "Open micro-lesson")
    p.node("e_locked", "end", "End")
    p.node("t_complete", "user", "Complete lesson + activities")
    p.node("g_quiz", "gateway", "Quiz included?")
    p.node("g_retry3", "gateway", "")
    p.node("t_answer", "user", "Answer quiz")
    p.node("t_grade", "service", "Grade + prepare feedback")
    p.node("g_passed", "gateway", "Passed?")
    p.node("t_feedback", "service", "Show feedback")
    p.node("t_saveres", "service", "Save progress + result")
    p.node("t_retryq", "user", "Retry quiz")
    p.node("g_another", "gateway", "Another attempt?")
    p.node("t_saveinc", "service", "Save incomplete progress")
    p.node("t_xp", "service", "Update XP, badges + streak")
    p.node("g_merge3", "gateway", "")
    p.node("t_dash", "user", "View progress dashboard")
    p.node("e_done3", "end", "End")
    p.flow("f03_1", "s3", "t_select")
    p.flow("f03_2", "t_select", "t_load")
    p.flow("f03_3", "t_load", "t_check")
    p.flow("f03_4", "t_check", "g_access")
    p.flow("f03_5", "g_access", "t_locked", "No")
    p.flow("f03_6", "g_access", "t_openlesson", "Yes")
    p.flow("f03_7", "t_locked", "e_locked")
    p.flow("f03_8", "t_openlesson", "t_complete")
    p.flow("f03_9", "t_complete", "g_quiz")
    p.flow("f03_10", "g_quiz", "g_retry3", "Yes")
    p.flow("f03_11", "g_retry3", "t_answer")
    p.flow("f03_12", "t_answer", "t_grade")
    p.flow("f03_13", "t_grade", "g_passed")
    p.flow("f03_14", "g_passed", "t_feedback", "No")
    p.flow("f03_15", "g_passed", "t_saveres", "Yes")
    p.flow("f03_16", "g_quiz", "t_saveres", "No")
    p.flow("f03_17", "t_feedback", "t_retryq")
    p.flow("f03_18", "t_retryq", "g_another")
    p.flow("f03_19", "g_another", "g_retry3", "Yes")
    p.flow("f03_20", "g_another", "t_saveinc", "No")
    p.flow("f03_21", "t_saveres", "t_xp")
    p.flow("f03_22", "t_xp", "g_merge3")
    p.flow("f03_23", "t_saveinc", "g_merge3")
    p.flow("f03_24", "g_merge3", "t_dash")
    p.flow("f03_25", "t_dash", "e_done3")
    procs.append(p)

    # ---------- 04 - Budget planning and AI explanation ----------
    p = Proc("Proc_04", "04 - Budget planning and AI explanation")
    p.node("s4", "start", "Start")
    p.node("g_reenter", "gateway", "")
    p.node("t_enter", "user", "Enter income, fixed expenses + goal")
    p.node("g_reval", "gateway", "")
    p.node("t_valamt", "service", "Validate amounts + required data")
    p.node("g_inputok", "gateway", "Input data valid?")
    p.node("t_valerr", "service", "Show validation errors")
    p.node("t_selrule", "user", "Select published allocation rule")
    p.node("t_correct4", "user", "Correct values")
    p.node("g_recheckrule", "gateway", "")
    p.node("t_checkrule", "service", "Check rule status + total = 100%")
    p.node("g_ruleok", "gateway", "Rule valid?")
    p.node("t_explainrule", "service", "Explain rule issue")
    p.node("t_calc", "service", "Calculate category allocations")
    p.node("t_chooserule", "user", "Choose another rule")
    p.node("t_checkfx", "service", "Check fixed expenses vs allocations")
    p.node("g_feasible", "gateway", "Budget feasible?")
    p.node("t_flag", "service", "Flag deficit / infeasible category")
    p.node("t_display", "service", "Display budget results + chart")
    p.node("t_adjust", "user", "Adjust budget inputs")
    p.node("t_saveplan", "service", "Save plan version")
    p.node("g_consent", "gateway", "AI consent given?")
    p.node("t_aggregate", "service", "Prepare aggregate numeric data only")
    p.node("t_skipai", "service", "Skip AI; use predefined guidance")
    p.node("t_reqai", "service", "Request AI explanation")
    p.node("g_airesp", "gateway", "Valid response within 10 sec?")
    p.node("t_ailbl", "service", "Show AI-labelled explanation")
    p.node("t_predef", "service", "Use predefined explanation")
    p.node("g_merge4", "gateway", "")
    p.node("t_review", "user", "Review saved budget")
    p.node("e_done4", "end", "End")
    p.flow("f04_1", "s4", "g_reenter")
    p.flow("f04_2", "g_reenter", "t_enter")
    p.flow("f04_3", "t_enter", "g_reval")
    p.flow("f04_4", "g_reval", "t_valamt")
    p.flow("f04_5", "t_valamt", "g_inputok")
    p.flow("f04_6", "g_inputok", "t_valerr", "No")
    p.flow("f04_7", "g_inputok", "t_selrule", "Yes")
    p.flow("f04_8", "t_valerr", "t_correct4")
    p.flow("f04_9", "t_correct4", "g_reenter", "Re-enter values")
    p.flow("f04_10", "t_selrule", "g_recheckrule")
    p.flow("f04_11", "g_recheckrule", "t_checkrule")
    p.flow("f04_12", "t_checkrule", "g_ruleok")
    p.flow("f04_13", "g_ruleok", "t_explainrule", "No")
    p.flow("f04_14", "g_ruleok", "t_calc", "Yes")
    p.flow("f04_15", "t_explainrule", "t_chooserule")
    p.flow("f04_16", "t_chooserule", "g_recheckrule", "Recheck rule")
    p.flow("f04_17", "t_calc", "t_checkfx")
    p.flow("f04_18", "t_checkfx", "g_feasible")
    p.flow("f04_19", "g_feasible", "t_flag", "No")
    p.flow("f04_20", "g_feasible", "t_display", "Yes")
    p.flow("f04_21", "t_flag", "t_adjust")
    p.flow("f04_22", "t_adjust", "g_reval", "Revalidate")
    p.flow("f04_23", "t_display", "t_saveplan")
    p.flow("f04_24", "t_saveplan", "g_consent")
    p.flow("f04_25", "g_consent", "t_aggregate", "Yes")
    p.flow("f04_26", "g_consent", "t_skipai", "No")
    p.flow("f04_27", "t_aggregate", "t_reqai")
    p.flow("f04_28", "t_reqai", "g_airesp")
    p.flow("f04_29", "g_airesp", "t_ailbl", "Yes")
    p.flow("f04_30", "g_airesp", "t_predef", "No")
    p.flow("f04_31", "t_ailbl", "g_merge4")
    p.flow("f04_32", "t_predef", "g_merge4")
    p.flow("f04_33", "t_skipai", "g_merge4")
    p.flow("f04_34", "g_merge4", "t_review")
    p.flow("f04_35", "t_review", "e_done4")
    procs.append(p)

    # ---------- 05 - 30-day financial simulation ----------
    p = Proc("Proc_05", "05 - 30-day financial simulation")
    p.node("s5", "start", "Start")
    p.node("t_scenario", "user", "Choose scenario")
    p.node("g_restart5", "gateway", "")
    p.node("t_loadsc", "service", "Load scenario + initialize Day 1")
    p.node("g_nextday", "gateway", "")
    p.node("t_event", "service", "Present daily event + options")
    p.node("t_decision", "user", "Choose decision")
    p.node("t_apply", "service", "Apply configured consequences")
    p.node("t_record", "service", "Record decision + lock prior days")
    p.node("t_upd", "service", "Update 5 indicators")
    p.node("g_crit", "gateway", "Critical threshold reached?")
    p.node("t_warn", "service", "Display warning")
    p.node("g_critmerge", "gateway", "")
    p.node("g_disaster", "gateway", "Disaster condition?")
    p.node("t_stop", "service", "Stop + show Financial Disaster")
    p.node("g_day30", "gateway", "Day 30 completed?")
    p.node("g_restartq", "gateway", "Restart simulation?")
    p.node("t_advance", "script", "Advance day counter")
    p.node("t_report", "service", "Generate + save 30-day report")
    p.node("t_reset", "service", "Reset values to Day 1")
    p.node("e_abort", "end", "End")
    p.node("g_xp", "gateway", "XP reward conditions met?")
    p.node("t_award", "service", "Award configured XP reward")
    p.node("t_final", "user", "Show final report + learning outcome")
    p.node("e_done5", "end", "End")
    p.flow("f05_1", "s5", "t_scenario")
    p.flow("f05_2", "t_scenario", "g_restart5")
    p.flow("f05_3", "g_restart5", "t_loadsc")
    p.flow("f05_4", "t_loadsc", "g_nextday")
    p.flow("f05_5", "g_nextday", "t_event")
    p.flow("f05_6", "t_event", "t_decision")
    p.flow("f05_7", "t_decision", "t_apply")
    p.flow("f05_8", "t_apply", "t_record")
    p.flow("f05_9", "t_record", "t_upd")
    p.flow("f05_10", "t_upd", "g_crit")
    p.flow("f05_11", "g_crit", "t_warn", "Yes")
    p.flow("f05_12", "t_warn", "g_critmerge")
    p.flow("f05_13", "g_crit", "g_critmerge", "No")
    p.flow("f05_14", "g_critmerge", "g_disaster")
    p.flow("f05_15", "g_disaster", "t_stop", "Yes")
    p.flow("f05_16", "g_disaster", "g_day30", "No")
    p.flow("f05_17", "t_stop", "g_restartq")
    p.flow("f05_18", "g_restartq", "t_reset", "Yes")
    p.flow("f05_19", "t_reset", "g_restart5", "Restart at Day 1")
    p.flow("f05_20", "g_restartq", "e_abort", "No")
    p.flow("f05_21", "g_day30", "t_advance", "No")
    p.flow("f05_22", "t_advance", "g_nextday", "Next day")
    p.flow("f05_23", "g_day30", "t_report", "Yes")
    p.flow("f05_24", "t_report", "g_xp")
    p.flow("f05_25", "g_xp", "t_award", "Yes")
    p.flow("f05_26", "g_xp", "t_final", "No")
    p.flow("f05_27", "t_award", "t_final")
    p.flow("f05_28", "t_final", "e_done5")
    procs.append(p)

    # ---------- 06 - Platform administration ----------
    p = Proc("Proc_06", "06 - Platform administration")
    p.node("s6", "start", "Start")
    p.node("t_reqop", "user", "Request admin operation")
    p.node("t_verrole", "service", "Verify role server-side")
    p.node("g_auth", "gateway", "Authorized admin?")
    p.node("t_deny", "service", "Deny + log access attempt")
    p.node("t_opendash", "service", "Open admin dashboard")
    p.node("e_deny", "end", "End")
    p.node("t_selmod", "user", "Select module")
    p.node("g_area", "gateway", "Select management area")
    p.node("t_accounts", "user", "Manage accounts + roles")
    p.node("t_content", "user", "Manage learning content + status")
    p.node("t_rules", "user", "Manage budget allocation rules")
    p.node("t_scen", "user", "Manage simulation scenarios")
    p.node("g_areamerge", "gateway", "")
    p.node("t_valchg", "service", "Validate changes + constraints")
    p.node("t_savechg", "service", "Save changes")
    p.node("t_apply6", "service", "Apply to future operations")
    p.node("e_done6", "end", "End")
    p.flow("f06_1", "s6", "t_reqop")
    p.flow("f06_2", "t_reqop", "t_verrole")
    p.flow("f06_3", "t_verrole", "g_auth")
    p.flow("f06_4", "g_auth", "t_deny", "No")
    p.flow("f06_5", "g_auth", "t_opendash", "Yes")
    p.flow("f06_6", "t_deny", "e_deny")
    p.flow("f06_7", "t_opendash", "t_selmod")
    p.flow("f06_8", "t_selmod", "g_area")
    p.flow("f06_9", "g_area", "t_accounts", "Accounts")
    p.flow("f06_10", "g_area", "t_content", "Content")
    p.flow("f06_11", "g_area", "t_rules", "Budget rules")
    p.flow("f06_12", "g_area", "t_scen", "Scenarios")
    p.flow("f06_13", "t_accounts", "g_areamerge")
    p.flow("f06_14", "t_content", "g_areamerge")
    p.flow("f06_15", "t_rules", "g_areamerge")
    p.flow("f06_16", "t_scen", "g_areamerge")
    p.flow("f06_17", "g_areamerge", "t_valchg")
    p.flow("f06_18", "t_valchg", "t_savechg")
    p.flow("f06_19", "t_savechg", "t_apply6")
    p.flow("f06_20", "t_apply6", "e_done6")
    procs.append(p)

    return procs


HEADER = (
    '<?xml version="1.0" encoding="UTF-8"?>\n'
    '<bpmn:definitions '
    'xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" '
    'xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI" '
    'xmlns:dc="http://www.omg.org/spec/DD/20100524/DC" '
    'xmlns:di="http://www.omg.org/spec/DD/20100524/DI" '
    'id="{defid}" targetNamespace="http://finlearn.unal.edu.co/bpmn" '
    'exporter="FINLEARN Workshop 2 - corrected" exporterVersion="3.0">'
)

# nombre de archivo limpio por proceso
FILE_NAMES = {
    "Proc_01": "FINLEARN_01_account_access.bpmn",
    "Proc_02": "FINLEARN_02_password_recovery.bpmn",
    "Proc_03": "FINLEARN_03_learning_gamification.bpmn",
    "Proc_04": "FINLEARN_04_budget_ai.bpmn",
    "Proc_05": "FINLEARN_05_simulation.bpmn",
    "Proc_06": "FINLEARN_06_administration.bpmn",
}


def write_standalone(p):
    """Un archivo .bpmn independiente por proceso (lo mas robusto en Bizagi)."""
    px, dx, _ = emit(p)
    doc = HEADER.format(defid=f"defs_{p.pid}") + "\n" + px + "\n" + dx + "\n</bpmn:definitions>\n"
    fn = FILE_NAMES[p.pid]
    with open(fn, "w", encoding="utf-8") as f:
        f.write(doc)
    return fn


def write_collaboration(procs):
    """Un unico archivo con 6 pools apilados verticalmente, sin solaparse."""
    POOL_LABEL_W = 30      # franja del nombre del pool (vertical)
    POOL_PAD = 40          # margen interno del pool
    POOL_GAP = 80          # separacion entre pools
    bodies = []            # <bpmn:process>
    participants = []      # <bpmn:participant>
    pool_shapes = []       # BPMNShape de cada pool
    content_shapes = []    # shapes/edges del contenido

    cur_y = 40
    for p in procs:
        # layout base para medir
        _, shapes_xml, bounds = emit(p, plane_el="Collab")
        minx, miny, maxx, maxy = bounds
        cw = maxx - minx
        ch = maxy - miny
        # desplazamiento: dejar franja de etiqueta a la izquierda + padding
        dx_off = (POOL_LABEL_W + POOL_PAD) - minx
        dy_off = (cur_y + POOL_PAD) - miny
        px, shapes_xml, _ = emit(p, dx_off=dx_off, dy_off=dy_off, plane_el="Collab")
        bodies.append(px)
        content_shapes.append(shapes_xml)
        pool_w = POOL_LABEL_W + POOL_PAD * 2 + cw
        pool_h = POOL_PAD * 2 + ch
        part_id = f"Part_{p.pid}"
        participants.append(f'    <bpmn:participant id="{part_id}" name="{esc(p.name)}" processRef="{p.pid}"/>')
        pool_shapes.append(f'      <bpmndi:BPMNShape id="{part_id}_di" bpmnElement="{part_id}" isHorizontal="true">')
        pool_shapes.append(f'        <dc:Bounds x="40" y="{int(cur_y)}" width="{int(pool_w)}" height="{int(pool_h)}"/>')
        pool_shapes.append('      </bpmndi:BPMNShape>')
        cur_y += pool_h + POOL_GAP

    collab = ['  <bpmn:collaboration id="Collab">'] + participants + ['  </bpmn:collaboration>']
    diagram = ['  <bpmndi:BPMNDiagram id="DI_Collab" name="FINLEARN - corrected processes">',
               '    <bpmndi:BPMNPlane id="Plane_Collab" bpmnElement="Collab">']
    diagram += pool_shapes
    diagram += content_shapes
    diagram += ['    </bpmndi:BPMNPlane>', '  </bpmndi:BPMNDiagram>']

    doc = (HEADER.format(defid="FINLEARN_defs") + "\n"
           + "\n".join(collab) + "\n"
           + "\n".join(bodies) + "\n"
           + "\n".join(diagram) + "\n</bpmn:definitions>\n")
    with open("FINLEARN_corrected.bpmn", "w", encoding="utf-8") as f:
        f.write(doc)


def main():
    procs = build_procs()
    for p in procs:
        fn = write_standalone(p)
        print("wrote", fn)
    write_collaboration(procs)
    print("wrote FINLEARN_corrected.bpmn (collaboration, 6 pools)")
    print("processes:", len(procs),
          "nodes:", sum(len(p.nodes) for p in procs),
          "flows:", sum(len(p.flows) for p in procs))


if __name__ == "__main__":
    main()
