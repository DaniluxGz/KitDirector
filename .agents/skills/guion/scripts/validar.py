#!/usr/bin/env python3
"""Validate script structure and optionally export clean narrator text.
This is a mechanical check, not a factual or editorial verification.

Uso:
  python validar.py guion.md --minutos 8
  python validar.py guion.md --minutos 8 --tts salida.txt [--pausas]
"""
import argparse
import re
import sys

FINAL = "Listo para la skill de escenas"
PROHIBIDAS = ["eres imparable", "no tienes límites", "no tienes limites", "confía en mí",
              "confia en mi", "yo gané", "yo gane"]
DESPEDIDAS = ["nos vemos en el siguiente", "nos vemos en el próximo", "hasta la próxima",
              "dale like", "suscríbete", "suscribete", "activa la campana"]
# Construcciones de arranque: se buscan al comienzo de una frase.
ARRANQUES = {
    "imagina": r"imag[ií]n(?:a|alo|ate|ese)\b",
    "piensa en / piénsalo": r"piensa en\b|pi[eé]nsalo\b|piensa\b",
    "ojo": r"ojo\b",
    "ahora sí": r"ahora s[ií]\b",
    "fíjate": r"f[ií]jate\b",
    "mira": r"mira\b",
}
ANALOGIA = re.compile(r"\b(es como|son como|como una|como un|parecido a|piénsalo como|pi[eé]nsalo como|se parece a)\b", re.I)
TAG = re.compile(r"^\[(NARRADOR|ACTOR|FILTRO|GRÁFICO|GRAFICO|PAUSA)\]\s*", re.I)
VERIF = re.compile(r"\s*\[(?:verificar[^\]]*|(?:[\w.-]+:)?[HF]\d+)\]", re.I)


def bloques(lineas):
    """Parse production tags only inside timed script blocks."""
    out = []
    active = False
    current = None
    for raw in lineas:
        ln = raw.strip()
        if ln.startswith("## ") or ln == FINAL:
            active = False
            current = None
        elif ln.startswith("### "):
            active = True
            current = None
        elif ln.startswith(("#", "---", "**")):
            current = None
        elif active:
            m = TAG.match(ln)
            if m:
                current = [m.group(1).upper(), ln[m.end():]]
                out.append(current)
            elif current is not None and ln:
                current[1] += " " + ln
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("archivo")
    ap.add_argument("--minutos", type=float, default=8)
    ap.add_argument("--tts")
    ap.add_argument("--pausas", action="store_true",
                    help="convierte [PAUSA x s] en <break time=\"x s\" /> en el texto TTS")
    ap.add_argument("--ppm", type=float, default=135)
    a = ap.parse_args()
    if not (0 < a.ppm < float("inf") and 0 < a.minutos < float("inf")):
        ap.error("Usa duración y ritmo positivos y finitos.")

    texto = open(a.archivo, encoding="utf-8").read()
    lineas = texto.splitlines()
    fallos, avisos = [], []

    # Cabecera y cierre
    if not lineas or not lineas[0].startswith("# GUION ·"):
        fallos.append("La primera línea debe empezar con '# GUION ·'.")
    cab = "\n".join(lineas[:6])
    for campo in ("**Forma:**", "**Título:**", "**Duración:**", "**Fecha:**", "**Versión:**"):
        if campo not in cab:
            fallos.append(f"Falta {campo} en la cabecera.")
    no_vacias = [l for l in lineas if l.strip()]
    if not no_vacias or no_vacias[-1].strip() != FINAL:
        fallos.append(f"La última línea debe ser exactamente: {FINAL}")
    if "## Datos por comprobar" not in texto:
        fallos.append("Falta la sección '## Datos por comprobar'.")

    # Parse only timed content, never appendix text.
    body = []
    end = 0
    section = None
    sections = []
    for raw in lineas:
        line = raw.strip()
        if line.startswith("## ") or line == FINAL:
            break
        body.append(line)
        if line.startswith("### "):
            match = re.fullmatch(r"### (\d+):([0-5]\d)\s*[–-]\s*(\d+):([0-5]\d) · (.+)", line)
            if not match:
                fallos.append("Tiempo inválido: " + line)
                continue
            m, sec, n, last = map(int, match.groups()[:4])
            start, stop = 60*m + sec, 60*n + last
            if start != end or stop <= start:
                fallos.append("Hueco, solapamiento o duración inválida: " + line)
            end = stop
            section = [line, stop-start, [], 0.0]
            sections.append(section)
        elif line and line != "---" and section is not None:
            tag = TAG.match(line)
            if not tag or not line[tag.end():].strip():
                fallos.append("Etiqueta ausente o vacía: " + line[:60])
                continue
            kind = tag.group(1).upper()
            value = line[tag.end():]
            section[2].append("PARODIA" if kind == "ACTOR" and value.startswith("PARODIA · ") else kind)
            if kind in ("FILTRO", "NARRADOR"):
                clean = VERIF.sub("",value).strip()
                if not clean or re.search(r"\[verificar|\[(?!\s*$)|\]|https?://|\*\*|<[^>]+>",clean,re.I) or re.search(r"\[verificar",value,re.I):
                    fallos.append("Locución vacía, con marcas o pendiente: " + line[:65])
                section[3] += len(clean.split())*60/a.ppm
            elif kind in ("ACTOR","PAUSA"):
                pattern = r"Duración:\s*(\d+(?:[.,]\d+)?)\s*s$" if kind=="ACTOR" else r"^(\d+(?:[.,]\d+)?)\s*s$"
                duration = re.search(pattern,value,re.I)
                if not duration or float(duration[1].replace(",","."))<=0:
                    fallos.append("Falta duración positiva: "+line[:60])
                else:
                    section[3] += float(duration[1].replace(",","."))
        elif TAG.match(line):
            fallos.append("Etiqueta fuera de bloque.")
    header = re.search(r"\*\*Duración:\*\*\s*(\d+):([0-5]\d)\b",cab)
    if not header or 60*int(header[1])+int(header[2])!=end:
        fallos.append("Duración de cabecera incompatible con la línea temporal.")
    for title, seconds, kinds, estimate in sections:
        if "NARRADOR" not in kinds:
            fallos.append("Falta narrador en "+title)
        pending = False
        for kind in kinds:
            if kind == "ACTOR":
                pending = True
            elif kind == "FILTRO":
                if not pending:
                    fallos.append("Filtro sin actor en "+title)
                pending = False
            elif kind == "NARRADOR" and pending:
                fallos.append("Falta filtro antes de narrar en "+title)
        if pending:
            fallos.append("Falta filtro en "+title)
        print(f"{title} · estimación {estimate:.1f} s de {seconds} s")
        if abs(seconds-estimate)>max(2,seconds*.12):
            avisos.append("Revisar tiempo de "+title)
    bl = bloques(body)
    if not any(et == "NARRADOR" for et, _ in bl):
        fallos.append("No hay [NARRADOR] dentro de bloques de guion.")
    # Require factual appendix only for V2 scripts carrying evidence IDs.
    evidence = set(re.findall(r"\[((?:[\w.-]+:)?[HF]\d+)\]", "\n".join(t for _, t in bl), re.I))
    if evidence and "## Trazabilidad factual" not in texto:
        fallos.append("Falta la sección '## Trazabilidad factual' para los IDs usados.")
    elif evidence:
        appendix = texto.split("## Trazabilidad factual", 1)[1].split("## Datos por comprobar", 1)[0]
        for ref in sorted(evidence):
            if not re.search(r"(?<![\w.:-])" + re.escape(ref) + r"(?![\w.:-])", appendix, re.I):
                fallos.append(f"ID {ref} sin entrada en trazabilidad factual.")

    # Filter pairing is already checked within each timed block.
    # Narrador
    # El texto de [FILTRO] lo dice el narrador: se cuenta y sale en el TTS.
    narr = [t for et, t in bl if et in ("NARRADOR", "FILTRO")]
    limpio = [re.sub(r"\s+", " ", VERIF.sub("", t)).strip() for t in narr]
    palabras = sum(len(t.split()) for t in limpio)
    # Silent time is explicit when provided; otherwise report unknown actor duration.
    silent = 0.0
    for et, t in bl:
        m = re.search(r"(?:Duraci[oó]n:\s*)?([\d]+[.,]?\d*)\s*s\b", t, re.I) if et == "PAUSA" else re.search(r"Duraci[oó]n:\s*([\d]+[.,]?\d*)\s*s\b", t, re.I) if et == "ACTOR" else None
        if m:
            silent += float(m.group(1).replace(",", "."))
        elif et in ("ACTOR", "PAUSA"):
            avisos.append(f"Duración no especificada en [{et}]; estimación parcial.")
    available = max(0, a.minutos * 60 - silent)
    lo, hi = available * a.ppm * .96 / 60, available * a.ppm * 1.04 / 60
    print(f"Palabras del narrador (sin etiquetas de evidencia): {palabras} ≈ {palabras / a.ppm:.1f} min a {a.ppm:g} ppm")
    print(f"Rango por ppm (±4 %) descontando silencios declarados para {a.minutos:g} min: {lo:.0f} a {hi:.0f}")
    if palabras > hi * 1.04:
        avisos.append("Más palabras de las que caben al ritmo indicado.")
    print(f"Silencios declarados: {silent:g} s · duración estimada: {palabras / a.ppm + silent / 60:.2f} min")
    if palabras < lo * 0.85:
        avisos.append("Muy por debajo del rango; explícalo en Supuestos de lectura (escenas y pausas).")

    for t in narr:
        s = VERIF.sub("", t)
        if re.search(r"\d|%|\$|€", s):
            avisos.append(f"Dígitos o símbolos en texto del narrador: «{s[:50]}…»")
        if re.search(r"\[[^\]]*\]", s):
            avisos.append(f"Corchetes en texto del narrador: «{s[:50]}…»")
        low = s.lower()
        for p in PROHIBIDAS:
            if p in low:
                fallos.append(f"Frase prohibida: «{p}»")
        for p in DESPEDIDAS:
            if p in low:
                avisos.append(f"Despedida fija o petición común detectada: «{p}»")
        if re.search(r"\b(vosotros|vuestr|habéis|podéis|vos\b|tenés|sos\b)", low):
            fallos.append("Vosotros o voseo en el narrador.")

    # Arranques y analogías por bloque
    por_bloque = []  # (titulo, texto hablado, hay_actor)
    actual = None
    for ln in body:
        if ln.startswith("### "):
            actual = [ln[4:].strip(), [], False]
            por_bloque.append(actual)
        elif actual is not None:
            m = TAG.match(ln.strip())
            if m and m.group(1).upper() in ("NARRADOR", "FILTRO"):
                actual[1].append(VERIF.sub("", ln.strip()[m.end():]))
            elif m and m.group(1).upper() == "ACTOR":
                actual[2] = True
    previo = set()
    for titulo, partes, hay_actor in por_bloque:
        texto_b = " ".join(partes)
        frases = re.split(r"(?<=[.!?¿])\s+|(?<=:)\s+", texto_b)
        usados = []
        for fr in frases:
            fr_l = fr.strip().lower().lstrip("¿¡«\"' ")
            fr_l = re.sub(r"^(pero|y|entonces|bueno)\s+", "", fr_l)
            for nombre, rx in ARRANQUES.items():
                if re.match(rx, fr_l):
                    usados.append(nombre)
        if len(usados) > 1:
            avisos.append(f"[ARRANQUES] Bloque «{titulo}»: {len(usados)} construcciones de arranque ({', '.join(usados)}); revisa la variedad.")
        rep = set(usados) & previo
        if rep:
            avisos.append(f"[ARRANQUES] Bloque «{titulo}» repite «{', '.join(sorted(rep))}» del bloque anterior.")
        previo = set(usados)
        n_an = len(ANALOGIA.findall(texto_b))
        if n_an > 1:
            avisos.append(f"[ANALOGÍAS] Bloque «{titulo}»: {n_an} marcas de analogía; revisa claridad.")
        if hay_actor and n_an >= 1:
            avisos.append(f"[ANALOGÍAS] Bloque «{titulo}» tiene escena del canal y además una analogía; comprueba que ambas aporten.")

    # [verificar]
    nver = sum(len(re.findall(r"\[verificar", t, re.I)) for _, t in bl)
    seccion = texto.split("## Datos por comprobar")[-1] if "## Datos por comprobar" in texto else ""
    items = len(re.findall(r"^\s*\d+\.\s", seccion, re.M))
    print(f"[verificar] en el guion: {nver} · ítems en 'Datos por comprobar': {items}")
    if nver and items == 0:
        fallos.append("Hay [verificar] pero la lista final está vacía.")
    if nver:
        avisos.append("Revisar pendientes: ninguna afirmación no respaldada debe narrarse como hecho.")

    print(f"Tarjetas del actor: {sum(1 for e, _ in bl if e == 'ACTOR')} · filtros: {sum(1 for e, _ in bl if e == 'FILTRO')} · pausas: {sum(1 for e, _ in bl if e == 'PAUSA')}")

    for f in fallos:
        print("FALLO:", f)
    for v in avisos:
        print("AVISO:", v)
    print("RESULTADO:", "OK" if not fallos else "CON FALLOS")

    if a.tts and not fallos:
        salida = []
        for et, t in bl:
            if et in ("NARRADOR", "FILTRO"):
                salida.append(re.sub(r"\s+", " ", VERIF.sub("", t)).strip())
            elif et == "PAUSA" and a.pausas:
                m = re.search(r"([\d]+[.,]?\d*)", t)
                if m:
                    salida.append(f'<break time="{m.group(1).replace(",", ".")}s" />')
        open(a.tts, "w", encoding="utf-8").write("\n\n".join(salida) + "\n")
        print("Texto TTS escrito en", a.tts)
    if a.tts and fallos:
        print("TTS no generado por fallos de formato o control.")
    sys.exit(1 if fallos else 0)


if __name__ == "__main__":
    main()
