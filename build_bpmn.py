#!/usr/bin/env python3
"""
Generador del archivo BPMN 2.0 corregido para FINLEARN.

Produce FINLEARN_corrected.bpmn con 6 procesos (colaboraciones/pools), cada uno
una corrección del diagrama equivalente del Workshop_2_Part_2:

  01 - Account access and registration
  02 - Password recovery
  03 - Learning and gamification
  04 - Budget planning and AI explanation
  05 - 30-day financial simulation
  06 - Platform administration

Se construye un layout vertical automático por proceso y se emite BPMNDI para
que el diagrama sea visible al importarlo en Bizagi / Camunda / bpmn.io.

Cada proceso se modela con BPMN correcto:
  - startEvent / endEvent tipados
  - userTask / serviceTask / scriptTask / sendTask según la naturaleza real
  - exclusiveGateway SIEMPRE emparejado (split con su merge) para los bucles
  - sequenceFlow con condición nombrada en las ramas del gateway
"""

import xml.sax.saxutils as sx

NS = {
    "bpmn": "http://www.omg.org/spec/BPMN/20100524/MODEL",
    "bpmndi": "http://www.omg.org/spec/BPMN/20100524/DI",
    "dc": "http://www.omg.org/spec/DD/20100524/DC",
    "di": "http://www.omg.org/spec/DD/20100524/DI",
}

# ---------- modelo ligero de nodos / flujos ----------

class Proc:
    def __init__(self, pid, name):
        self.pid = pid
        self.name = name
        self.nodes = []        # (id, kind, name, x, y, w, h)
        self.flows = []        # (id, src, tgt, name, waypoints)
        self._auto_y = 160
        self.col_x = {}        # columna -> x

    def node(self, nid, kind, name, x, y, w=None, h=None):
        if kind in ("start", "end", "endTerminate"):
            w = w or 36; h = h or 36
        elif kind == "gateway":
            w = w or 50; h = h or 50
        else:
            w = w or 150; h = h or 70
        self.nodes.append((nid, kind, name, x, y, w, h))
        return nid

    def flow(self, fid, src, tgt, name="", waypoints=None):
        self.flows.append((fid, src, tgt, name, waypoints))
        return fid


def esc(s):
    return sx.escape(s or "")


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


def emit_process(p):
    """Devuelve (process_xml, diagram_xml)."""
    # incoming / outgoing por nodo
    inc = {n[0]: [] for n in p.nodes}
    out = {n[0]: [] for n in p.nodes}
    for fid, src, tgt, name, wp in p.flows:
        out[src].append(fid)
        inc[tgt].append(fid)

    lines = [f'  <bpmn:process id="{p.pid}" name="{esc(p.name)}" isExecutable="false">']
    for nid, kind, name, x, y, w, h in p.nodes:
        tag = KIND_TAG[kind]
        attrs = f'id="{nid}"'
        if name:
            attrs += f' name="{esc(name)}"'
        inner = ""
        for fid in inc[nid]:
            inner += f'\n      <bpmn:incoming>{fid}</bpmn:incoming>'
        for fid in out[nid]:
            inner += f'\n      <bpmn:outgoing>{fid}</bpmn:outgoing>'
        if kind == "endTerminate":
            inner += '\n      <bpmn:terminateEventDefinition/>'
        if inner:
            lines.append(f'    <bpmn:{tag} {attrs}>{inner}\n    </bpmn:{tag}>')
        else:
            lines.append(f'    <bpmn:{tag} {attrs}/>')
    for fid, src, tgt, name, wp in p.flows:
        a = f'id="{fid}" sourceRef="{src}" targetRef="{tgt}"'
        if name:
            a += f' name="{esc(name)}"'
        lines.append(f'    <bpmn:sequenceFlow {a}/>')
    lines.append('  </bpmn:process>')
    process_xml = "\n".join(lines)

    # ----- diagrama -----
    pos = {n[0]: (n[3], n[4], n[5], n[6]) for n in p.nodes}
    d = [f'  <bpmndi:BPMNDiagram id="DI_{p.pid}">',
         f'    <bpmndi:BPMNPlane id="Plane_{p.pid}" bpmnElement="{p.pid}">']
    for nid, kind, name, x, y, w, h in p.nodes:
        d.append(f'      <bpmndi:BPMNShape id="{nid}_di" bpmnElement="{nid}">')
        d.append(f'        <dc:Bounds x="{x}" y="{y}" width="{w}" height="{h}"/>')
        if kind in ("start", "end", "endTerminate", "gateway") and name:
            lx = x - 20; ly = y + h + 4
            d.append('        <bpmndi:BPMNLabel>')
            d.append(f'          <dc:Bounds x="{lx}" y="{ly}" width="{w+40}" height="24"/>')
            d.append('        </bpmndi:BPMNLabel>')
        d.append('      </bpmndi:BPMNShape>')
    for fid, src, tgt, name, wp in p.flows:
        sx0, sy0, sw, sh = pos[src]
        tx0, ty0, tw, th = pos[tgt]
        if wp:
            points = wp
        else:
            # ruta ortogonal simple: salida por abajo del origen, entrada por arriba del destino
            scx, scy = sx0 + sw / 2, sy0 + sh
            tcx, tcy = tx0 + tw / 2, ty0
            if abs(scx - tcx) < 2:
                points = [(scx, scy), (tcx, tcy)]
            else:
                midy = (scy + tcy) / 2
                points = [(scx, scy), (scx, midy), (tcx, midy), (tcx, tcy)]
        d.append(f'      <bpmndi:BPMNEdge id="{fid}_di" bpmnElement="{fid}">')
        for (px, py) in points:
            d.append(f'        <di:waypoint x="{int(px)}" y="{int(py)}"/>')
        if name:
            mx, my = points[len(points)//2]
            d.append('        <bpmndi:BPMNLabel>')
            d.append(f'          <dc:Bounds x="{int(mx)+4}" y="{int(my)-10}" width="90" height="20"/>')
            d.append('        </bpmndi:BPMNLabel>')
        d.append('      </bpmndi:BPMNEdge>')
    d.append('    </bpmndi:BPMNPlane>')
    d.append('  </bpmndi:BPMNDiagram>')
    return process_xml, "\n".join(d)


# columnas de layout reutilizables
CX = 400   # centro
LX = 180   # izquierda
RX = 620   # derecha
FX = 860   # extremo derecho


def build():
    procs = []

    # =====================================================================
    # 01 - Account access and registration
    # Correcciones:
    #  - El "split" de registro vs sign-in es un XOR gateway EXPLICITO.
    #  - Cada rama de decision tiene su MERGE (gateway de union) en vez de
    #    bucles con flechas discontinuas sueltas (RECHECK / RETRY).
    #  - "Resolve user role" se modela como exclusiveGateway (era un rombo mal
    #    usado como tarea); sus ramas llevan condicion (Learner / Administrator).
    #  - Un unico End por rama de negocio, correctamente tipado.
    # =====================================================================
    p = Proc("Proc_01", "01 - Account access and registration")
    y = 120; step = 110
    p.node("s1", "start", "Start", CX, y); y += step
    p.node("t_choose", "user", "Choose account action", CX-50, y); y += step
    p.node("g_regsel", "gateway", "Registration selected?", CX, y); y += step
    # rama YES (registro) a la izquierda, NO (sign-in) a la derecha
    p.node("t_regdetails", "user", "Enter registration details", LX-50, y)
    p.node("t_signin", "user", "Enter email + password", RX-50, y); y += step
    p.node("g_recheck", "gateway", "", LX, y)  # merge del bucle RECHECK (registro)
    p.node("g_retry", "gateway", "", RX, y)    # merge del bucle RETRY (sign-in)
    y += step
    p.node("t_validate", "service", "Validate fields + unique email", LX-50, y)
    p.node("t_verify", "service", "Verify credentials + active status", RX-50, y); y += step
    p.node("g_email", "gateway", "Email available?", LX, y)
    p.node("g_cred", "gateway", "Valid credentials and active?", RX, y); y += step
    # ramas
    p.node("t_duperr", "service", "Show duplicate-email error", LX-230, y)
    p.node("t_hash", "service", "Hash password + create account", LX-50, y)
    p.node("t_sinerr", "service", "Show sign-in error", RX-50, y)
    p.node("g_role", "gateway", "Resolve user role", FX, y); y += step
    p.node("t_correct", "user", "Correct registration details", LX-230, y)
    p.node("t_regconf", "service", "Show registration confirmation", LX-50, y)
    p.node("t_retrysin", "user", "Retry sign-in", RX-50, y)
    p.node("t_learner", "service", "Open learner dashboard", FX-120, y)
    p.node("t_admin", "service", "Open admin dashboard", FX+120, y); y += step
    p.node("e_reg", "end", "End", LX-50+57, y)
    p.node("e_learner", "end", "End", FX-120+57, y)
    p.node("e_admin", "end", "End", FX+120+57, y)

    f = p.flow
    f("f01_1", "s1", "t_choose")
    f("f01_2", "t_choose", "g_regsel")
    f("f01_3", "g_regsel", "t_regdetails", "Yes")
    f("f01_4", "g_regsel", "t_signin", "No - sign in")
    f("f01_5", "t_regdetails", "g_recheck")
    f("f01_6", "g_recheck", "t_validate")
    f("f01_7", "t_validate", "g_email")
    f("f01_8", "g_email", "t_duperr", "No")
    f("f01_9", "g_email", "t_hash", "Yes")
    f("f01_10", "t_duperr", "t_correct")
    # bucle RECHECK: corregir -> volver al merge (no flecha suelta)
    f("f01_11", "t_correct", "g_recheck", "Recheck")
    f("f01_12", "t_hash", "t_regconf")
    f("f01_13", "t_regconf", "e_reg")
    f("f01_14", "t_signin", "g_retry")
    f("f01_15", "g_retry", "t_verify")
    f("f01_16", "t_verify", "g_cred")
    f("f01_17", "g_cred", "t_sinerr", "No")
    f("f01_18", "g_cred", "g_role", "Yes")
    f("f01_19", "t_sinerr", "t_retrysin")
    # bucle RETRY: volver al merge
    f("f01_20", "t_retrysin", "g_retry", "Retry")
    f("f01_21", "g_role", "t_learner", "Learner")
    f("f01_22", "g_role", "t_admin", "Administrator")
    f("f01_23", "t_learner", "e_learner")
    f("f01_24", "t_admin", "e_admin")
    procs.append(p)

    # =====================================================================
    # 02 - Password recovery
    # Correcciones:
    #  - El gateway "Matching account exists?" tiene ambos caminos (Yes/No)
    #    convergiendo en un MERGE antes de "Show neutral confirmation"
    #    (BR-04: respuesta neutral, no revela si la cuenta existe).
    #  - "Send reset link by email" tipado como sendTask (mensaje a Email service).
    #  - Flujo lineal correcto, eventos de inicio/fin tipados.
    # =====================================================================
    p = Proc("Proc_02", "02 - Password recovery")
    y = 120; step = 100
    p.node("s2", "start", "Start", CX, y); y += step
    p.node("t_req", "user", "Request password recovery", CX-50, y); y += step
    p.node("t_priv", "service", "Process request privately", CX-50, y); y += step
    p.node("g_match", "gateway", "Matching account exists?", CX, y); y += step
    p.node("t_token", "service", "Generate expiring one-time token", CX-220, y); y += step
    p.node("t_send", "send", "Send reset link by email", CX-220, y); y += step
    p.node("g_neutral", "gateway", "", CX, y); y += step  # merge Yes/No
    p.node("t_confirm", "service", "Show neutral confirmation", CX-50, y); y += step
    p.node("t_open", "user", "Open reset link", CX-50, y); y += step
    p.node("t_valtok", "service", "Validate token, expiry + usage", CX-50, y); y += step
    p.node("g_valid", "gateway", "Valid and unused?", CX, y); y += step
    p.node("t_invalid", "service", "Show invalid / expired link", CX-230, y)
    p.node("t_newpw", "user", "Enter new password", CX+130, y); y += step
    p.node("e_inv", "end", "End", CX-230+57, y)
    p.node("t_savepw", "service", "Save password hash + consume token", CX+130, y); y += step
    p.node("t_done", "service", "Confirm reset", CX+130, y); y += step
    p.node("e_ok", "end", "End", CX+130+57, y)

    f = p.flow
    f("f02_1", "s2", "t_req")
    f("f02_2", "t_req", "t_priv")
    f("f02_3", "t_priv", "g_match")
    f("f02_4", "g_match", "t_token", "Yes")
    f("f02_5", "t_token", "t_send")
    f("f02_6", "t_send", "g_neutral")
    f("f02_7", "g_match", "g_neutral", "No",
      [(425, 395), (640, 395), (640, 695), (425, 695)])
    f("f02_8", "g_neutral", "t_confirm")
    f("f02_9", "t_confirm", "t_open")
    f("f02_10", "t_open", "t_valtok")
    f("f02_11", "t_valtok", "g_valid")
    f("f02_12", "g_valid", "t_invalid", "No")
    f("f02_13", "g_valid", "t_newpw", "Yes")
    f("f02_14", "t_invalid", "e_inv")
    f("f02_15", "t_newpw", "t_savepw")
    f("f02_16", "t_savepw", "t_done")
    f("f02_17", "t_done", "e_ok")
    procs.append(p)

    # =====================================================================
    # 03 - Learning and gamification
    # Correcciones:
    #  - El bucle "Retry quiz" se cierra sobre un MERGE gateway que precede a
    #    "Answer quiz" (antes era una flecha discontinua suelta -> "Answer quiz").
    #  - Gateways "Quiz included?", "Passed?", "Another attempt?" emparejados y
    #    con sus ramas etiquetadas.
    #  - Las dos ramas que llegan a "View progress dashboard" pasan por un MERGE.
    # =====================================================================
    p = Proc("Proc_03", "03 - Learning and gamification")
    y = 120; step = 95
    p.node("s3", "start", "Start", CX, y); y += step
    p.node("t_select", "user", "Select route / level / module", CX-50, y); y += step
    p.node("t_load", "service", "Load published content", CX-50, y); y += step
    p.node("t_check", "service", "Check publication + prerequisites", CX-50, y); y += step
    p.node("g_access", "gateway", "Access allowed?", CX, y); y += step
    p.node("t_locked", "service", "Show locked lesson + requirements", CX-250, y)
    p.node("t_openlesson", "user", "Open micro-lesson", CX+80, y); y += step
    p.node("e_locked", "end", "End", CX-250+57, y)
    p.node("t_complete", "user", "Complete lesson + activities", CX+80, y); y += step
    p.node("g_quiz", "gateway", "Quiz included?", CX+130, y); y += step
    p.node("g_retry3", "gateway", "", CX-120, y); y += step  # merge del bucle retry
    p.node("t_answer", "user", "Answer quiz", CX-170, y); y += step
    p.node("t_grade", "service", "Grade + prepare feedback", CX-170, y); y += step
    p.node("g_passed", "gateway", "Passed?", CX-120, y); y += step
    p.node("t_feedback", "service", "Show feedback", CX-320, y)
    p.node("t_saveres", "service", "Save progress + result", CX+80, y); y += step
    p.node("t_retryq", "user", "Retry quiz", CX-320, y); y += step
    p.node("g_another", "gateway", "Another attempt?", CX-270, y); y += step
    p.node("t_saveinc", "service", "Save incomplete progress", CX-320, y)
    p.node("t_xp", "service", "Update XP, badges + streak", CX+80, y); y += step
    p.node("g_merge3", "gateway", "", CX, y); y += step  # merge antes del dashboard
    p.node("t_dash", "user", "View progress dashboard", CX-50, y); y += step
    p.node("e_done3", "end", "End", CX+7, y)

    f = p.flow
    f("f03_1", "s3", "t_select")
    f("f03_2", "t_select", "t_load")
    f("f03_3", "t_load", "t_check")
    f("f03_4", "t_check", "g_access")
    f("f03_5", "g_access", "t_locked", "No")
    f("f03_6", "g_access", "t_openlesson", "Yes")
    f("f03_7", "t_locked", "e_locked")
    f("f03_8", "t_openlesson", "t_complete")
    f("f03_9", "t_complete", "g_quiz")
    f("f03_10", "g_quiz", "g_retry3", "Yes")
    f("f03_11", "g_retry3", "t_answer")
    f("f03_12", "t_answer", "t_grade")
    f("f03_13", "t_grade", "g_passed")
    f("f03_14", "g_passed", "t_feedback", "No")
    f("f03_15", "g_passed", "t_saveres", "Yes")
    f("f03_16", "g_quiz", "t_saveres", "No",
      [(555, 1255), (640, 1255), (640, 1440), (555, 1440)])
    f("f03_17", "t_feedback", "t_retryq")
    f("f03_18", "t_retryq", "g_another")
    f("f03_19", "g_another", "g_retry3", "Yes",
      [(255, 1810), (150, 1810), (150, 1070), (355, 1070)])
    f("f03_20", "g_another", "t_saveinc", "No")
    f("f03_21", "t_saveres", "t_xp")
    f("f03_22", "t_xp", "g_merge3")
    f("f03_23", "t_saveinc", "g_merge3")
    f("f03_24", "g_merge3", "t_dash")
    f("f03_25", "t_dash", "e_done3")
    procs.append(p)

    # =====================================================================
    # 04 - Budget planning and AI explanation
    # Correcciones:
    #  - Tres bucles (RE-ENTER VALUES, REVALIDATE, RECHECK RULE) se cierran
    #    sobre MERGE gateways explicitos, no flechas discontinuas sueltas.
    #  - BR-37/BR-38: "Prepare aggregate numeric data only" es serviceTask.
    #  - BR-40: gateway "Valid response within 10 sec?" con fallback a
    #    "Use predefined explanation".
    #  - Ramas de todos los gateways con condicion; merges antes de converger.
    # =====================================================================
    p = Proc("Proc_04", "04 - Budget planning and AI explanation")
    y = 120; step = 92
    p.node("s4", "start", "Start", CX, y); y += step
    p.node("g_reenter", "gateway", "", CX, y); y += step  # merge RE-ENTER VALUES
    p.node("t_enter", "user", "Enter income, fixed expenses + goal", CX-50, y); y += step
    p.node("g_reval", "gateway", "", CX, y); y += step     # merge REVALIDATE
    p.node("t_valamt", "service", "Validate amounts + required data", CX-50, y); y += step
    p.node("g_inputok", "gateway", "Input data valid?", CX, y); y += step
    p.node("t_valerr", "service", "Show validation errors", CX-250, y)
    p.node("t_selrule", "user", "Select published allocation rule", CX+120, y); y += step
    p.node("t_correct4", "user", "Correct values", CX-250, y)
    p.node("g_recheckrule", "gateway", "", CX+170, y); y += step  # merge RECHECK RULE
    p.node("t_checkrule", "service", "Check rule status + total = 100%", CX+120, y); y += step
    p.node("g_ruleok", "gateway", "Rule valid?", CX+170, y); y += step
    p.node("t_explainrule", "service", "Explain rule issue", CX-120, y)
    p.node("t_calc", "service", "Calculate category allocations", CX+120, y); y += step
    p.node("t_chooserule", "user", "Choose another rule", CX-120, y)
    p.node("t_checkfx", "service", "Check fixed expenses vs allocations", CX+120, y); y += step
    p.node("g_feasible", "gateway", "Budget feasible?", CX+170, y); y += step
    p.node("t_flag", "service", "Flag deficit / infeasible category", CX-120, y)
    p.node("t_display", "service", "Display budget results + chart", CX+120, y); y += step
    p.node("t_adjust", "user", "Adjust budget inputs", CX-120, y)
    p.node("t_saveplan", "service", "Save plan version", CX+120, y); y += step
    p.node("g_consent", "gateway", "AI consent given?", CX+170, y); y += step
    p.node("t_aggregate", "service", "Prepare aggregate numeric data only", CX-120, y)
    p.node("t_skipai", "service", "Skip AI; use predefined guidance", CX+320, y); y += step
    p.node("t_reqai", "service", "Request AI explanation", CX-120, y); y += step
    p.node("g_airesp", "gateway", "Valid response within 10 sec?", CX-70, y); y += step
    p.node("t_ailbl", "service", "Show AI-labelled explanation", CX-280, y)
    p.node("t_predef", "service", "Use predefined explanation", CX+60, y); y += step
    p.node("g_merge4", "gateway", "", CX+170, y); y += step  # merge final
    p.node("t_review", "user", "Review saved budget", CX+120, y); y += step
    p.node("e_done4", "end", "End", CX+170+7, y)

    f = p.flow
    f("f04_1", "s4", "g_reenter")
    f("f04_2", "g_reenter", "t_enter")
    f("f04_3", "t_enter", "g_reval")
    f("f04_4", "g_reval", "t_valamt")
    f("f04_5", "t_valamt", "g_inputok")
    f("f04_6", "g_inputok", "t_valerr", "No")
    f("f04_7", "g_inputok", "t_selrule", "Yes")
    f("f04_8", "t_valerr", "t_correct4")
    f("f04_9", "t_correct4", "g_reenter", "Re-enter values",
      [(150, 755), (90, 755), (90, 160), (375, 160)])
    f("f04_10", "t_selrule", "g_recheckrule")
    f("f04_11", "g_recheckrule", "t_checkrule")
    f("f04_12", "t_checkrule", "g_ruleok")
    f("f04_13", "g_ruleok", "t_explainrule", "No")
    f("f04_14", "g_ruleok", "t_calc", "Yes")
    f("f04_15", "t_explainrule", "t_chooserule")
    f("f04_16", "t_chooserule", "g_recheckrule", "Recheck rule",
      [(280, 1030), (120, 1030), (120, 802), (545, 802)])
    f("f04_17", "t_calc", "t_checkfx")
    f("f04_18", "t_checkfx", "g_feasible")
    f("f04_19", "g_feasible", "t_flag", "No")
    f("f04_20", "g_feasible", "t_display", "Yes")
    f("f04_21", "t_flag", "t_adjust")
    f("f04_22", "t_adjust", "g_reval", "Revalidate",
      [(280, 1398), (60, 1398), (60, 388), (375, 388)])
    f("f04_23", "t_display", "t_saveplan")
    f("f04_24", "t_saveplan", "g_consent")
    f("f04_25", "g_consent", "t_aggregate", "Yes")
    f("f04_26", "g_consent", "t_skipai", "No")
    f("f04_27", "t_aggregate", "t_reqai")
    f("f04_28", "t_reqai", "g_airesp")
    f("f04_29", "g_airesp", "t_ailbl", "Yes")
    f("f04_30", "g_airesp", "t_predef", "No")
    f("f04_31", "t_ailbl", "g_merge4", "",
      [(205, 2048), (205, 2140), (595, 2140)])
    f("f04_32", "t_predef", "g_merge4")
    f("f04_33", "t_skipai", "g_merge4", "",
      [(815, 1858), (815, 2140), (595, 2140)])
    f("f04_34", "g_merge4", "t_review")
    f("f04_35", "t_review", "e_done4")
    procs.append(p)

    # =====================================================================
    # 05 - 30-day financial simulation
    # Correcciones:
    #  - Los bucles NEXT DAY y RESTART AT DAY 1 se cierran sobre MERGE gateways
    #    (antes flechas discontinuas sueltas).
    #  - Gateways "Critical threshold reached?", "Disaster condition?",
    #    "Day 30 completed?", "Restart simulation?", "XP reward conditions met?"
    #    emparejados y con ramas con condicion.
    #  - BR-29/BR-30: disaster detiene y restart arranca en dia 1.
    # =====================================================================
    p = Proc("Proc_05", "05 - 30-day financial simulation")
    y = 120; step = 90
    p.node("s5", "start", "Start", CX, y); y += step
    p.node("t_scenario", "user", "Choose scenario", CX-50, y); y += step
    p.node("g_restart5", "gateway", "", CX, y); y += step   # merge RESTART AT DAY 1
    p.node("t_loadsc", "service", "Load scenario + initialize Day 1", CX-50, y); y += step
    p.node("g_nextday", "gateway", "", CX, y); y += step     # merge NEXT DAY
    p.node("t_event", "service", "Present daily event + options", CX-50, y); y += step
    p.node("t_decision", "user", "Choose decision", CX-50, y); y += step
    p.node("t_apply", "service", "Apply configured consequences", CX-50, y); y += step
    p.node("t_record", "service", "Record decision + lock prior days", CX-50, y); y += step
    p.node("t_upd", "service", "Update 5 indicators", CX-50, y); y += step
    p.node("g_crit", "gateway", "Critical threshold reached?", CX, y); y += step
    p.node("t_warn", "service", "Display warning", CX-250, y); y += step
    p.node("g_critmerge", "gateway", "", CX, y); y += step   # merge Yes/No del critical
    p.node("g_disaster", "gateway", "Disaster condition?", CX, y); y += step
    p.node("t_stop", "service", "Stop + show Financial Disaster", CX-280, y)
    p.node("g_day30", "gateway", "Day 30 completed?", CX+120, y); y += step
    p.node("g_restartq", "gateway", "Restart simulation?", CX-230, y)
    p.node("t_advance", "script", "Advance day counter", CX+40, y)
    p.node("t_report", "service", "Generate + save 30-day report", CX+300, y); y += step
    p.node("t_reset", "service", "Reset values to Day 1", CX-280, y)
    p.node("e_abort", "end", "End", CX+40+57, y)
    p.node("g_xp", "gateway", "XP reward conditions met?", CX+350, y); y += step
    p.node("t_award", "service", "Award configured XP reward", CX+180, y); y += step
    p.node("t_final", "user", "Show final report + learning outcome", CX+300, y); y += step
    p.node("e_done5", "end", "End", CX+300+57, y)

    f = p.flow
    f("f05_1", "s5", "t_scenario")
    f("f05_2", "t_scenario", "g_restart5")
    f("f05_3", "g_restart5", "t_loadsc")
    f("f05_4", "t_loadsc", "g_nextday")
    f("f05_5", "g_nextday", "t_event")
    f("f05_6", "t_event", "t_decision")
    f("f05_7", "t_decision", "t_apply")
    f("f05_8", "t_apply", "t_record")
    f("f05_9", "t_record", "t_upd")
    f("f05_10", "t_upd", "g_crit")
    f("f05_11", "g_crit", "t_warn", "Yes")
    f("f05_12", "t_warn", "g_critmerge")
    f("f05_13", "g_crit", "g_critmerge", "No",
      [(425, 1025), (560, 1025), (560, 1205), (425, 1205)])
    f("f05_14", "g_critmerge", "g_disaster")
    f("f05_15", "g_disaster", "t_stop", "Yes")
    f("f05_16", "g_disaster", "g_day30", "No")
    f("f05_17", "t_stop", "g_restartq")
    f("f05_18", "g_restartq", "t_reset", "Yes")
    f("f05_19", "t_reset", "g_restart5", "Restart at Day 1",
      [(190, 1740), (70, 1740), (70, 300), (375, 300)])
    f("f05_20", "g_restartq", "e_abort", "No",
      [(220, 1565), (497, 1565), (497, 1650)])
    f("f05_21", "g_day30", "t_advance", "No")
    f("f05_22", "t_advance", "g_nextday", "Next day",
      [(497, 1565), (497, 1620), (100, 1620), (100, 480), (375, 480)])
    f("f05_23", "g_day30", "t_report", "Yes")
    f("f05_24", "t_report", "g_xp")
    f("f05_25", "g_xp", "t_award", "Yes")
    f("f05_26", "g_xp", "t_final", "No",
      [(775, 1655), (900, 1655), (900, 1835), (745, 1835)])
    f("f05_27", "t_award", "t_final")
    f("f05_28", "t_final", "e_done5")
    procs.append(p)

    # =====================================================================
    # 06 - Platform administration
    # Correcciones:
    #  - BR-36: "Verify role server-side" como serviceTask y gateway
    #    "Authorized admin?" (autorizacion en servidor, no ocultando UI).
    #  - "Select management area" era un rombo con 4 salidas sin condiciones:
    #    se modela como exclusiveGateway con 4 ramas con condicion, y las 4
    #    tareas convergen en un MERGE gateway antes de "Validate changes".
    # =====================================================================
    p = Proc("Proc_06", "06 - Platform administration")
    y = 120; step = 100
    p.node("s6", "start", "Start", CX, y); y += step
    p.node("t_reqop", "user", "Request admin operation", CX-50, y); y += step
    p.node("t_verrole", "service", "Verify role server-side", CX-50, y); y += step
    p.node("g_auth", "gateway", "Authorized admin?", CX, y); y += step
    p.node("t_deny", "service", "Deny + log access attempt", CX-250, y)
    p.node("t_opendash", "service", "Open admin dashboard", CX+100, y); y += step
    p.node("e_deny", "end", "End", CX-250+57, y)
    p.node("t_selmod", "user", "Select module", CX+100, y); y += step
    p.node("g_area", "gateway", "Select management area", CX+150, y); y += step
    p.node("t_accounts", "user", "Manage accounts + roles", CX-320, y)
    p.node("t_content", "user", "Manage learning content + status", CX-100, y)
    p.node("t_rules", "user", "Manage budget allocation rules", CX+200, y)
    p.node("t_scen", "user", "Manage simulation scenarios", CX+500, y); y += step
    p.node("g_areamerge", "gateway", "", CX+150, y); y += step  # merge de las 4 ramas
    p.node("t_valchg", "service", "Validate changes + constraints", CX+100, y); y += step
    p.node("t_savechg", "service", "Save changes", CX+100, y); y += step
    p.node("t_apply6", "service", "Apply to future operations", CX+100, y); y += step
    p.node("e_done6", "end", "End", CX+100+57, y)

    f = p.flow
    f("f06_1", "s6", "t_reqop")
    f("f06_2", "t_reqop", "t_verrole")
    f("f06_3", "t_verrole", "g_auth")
    f("f06_4", "g_auth", "t_deny", "No")
    f("f06_5", "g_auth", "t_opendash", "Yes")
    f("f06_6", "t_deny", "e_deny")
    f("f06_7", "t_opendash", "t_selmod")
    f("f06_8", "t_selmod", "g_area")
    f("f06_9", "g_area", "t_accounts", "Accounts")
    f("f06_10", "g_area", "t_content", "Content")
    f("f06_11", "g_area", "t_rules", "Budget rules")
    f("f06_12", "g_area", "t_scen", "Scenarios")
    f("f06_13", "t_accounts", "g_areamerge")
    f("f06_14", "t_content", "g_areamerge")
    f("f06_15", "t_rules", "g_areamerge")
    f("f06_16", "t_scen", "g_areamerge")
    f("f06_17", "g_areamerge", "t_valchg")
    f("f06_18", "t_valchg", "t_savechg")
    f("f06_19", "t_savechg", "t_apply6")
    f("f06_20", "t_apply6", "e_done6")
    procs.append(p)

    # ---- ensamblar documento ----
    header = (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        '<bpmn:definitions '
        'xmlns:bpmn="http://www.omg.org/spec/BPMN/20100524/MODEL" '
        'xmlns:bpmndi="http://www.omg.org/spec/BPMN/20100524/DI" '
        'xmlns:dc="http://www.omg.org/spec/DD/20100524/DC" '
        'xmlns:di="http://www.omg.org/spec/DD/20100524/DI" '
        'id="FINLEARN_defs" targetNamespace="http://finlearn.unal.edu.co/bpmn" '
        'exporter="FINLEARN Workshop 2 - corrected" exporterVersion="1.0">'
    )
    body = []
    diagrams = []
    for p in procs:
        px, dx = emit_process(p)
        body.append(px)
        diagrams.append(dx)
    doc = header + "\n" + "\n".join(body) + "\n" + "\n".join(diagrams) + "\n</bpmn:definitions>\n"
    with open("FINLEARN_corrected.bpmn", "w", encoding="utf-8") as f:
        f.write(doc)
    print("wrote FINLEARN_corrected.bpmn")
    print("processes:", len(procs))
    print("total nodes:", sum(len(p.nodes) for p in procs))
    print("total flows:", sum(len(p.flows) for p in procs))


if __name__ == "__main__":
    build()
