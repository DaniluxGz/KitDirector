"""Compare or export clean voice and show planned silent intervals."""
import argparse
import re
from pathlib import Path

def parse(text):
    # Ignore metadata before timed headings and stop before the appendix.
    active = False
    spoken, gaps = [], []
    pending = False
    for number, raw in enumerate(text.splitlines(),1):
        line = raw.strip()
        if line.startswith("## ") or line == "Listo para la skill de escenas":
            break
        if line.startswith("### "):
            if pending:
                raise ValueError("Falta FILTRO antes del bloque siguiente")
            active = True
            continue
        if not active or not line or line == "---":
            continue
        tag = re.fullmatch(r"\[(NARRADOR|FILTRO|ACTOR|GR[AÁ]FICO|PAUSA)\]\s*(.+)",line)
        if not tag:
            raise ValueError(f"Línea {number} sin etiqueta reconocida")
        kind, value = tag.groups()
        if kind in ("NARRADOR","FILTRO"):
            if (kind=="FILTRO") != pending:
                raise ValueError(f"Revisar FILTRO en línea {number}")
            pending=False
            value=re.sub(r"\s*\[(?:[\w.-]+:)?[HF]\d+\]","",value,flags=re.I).strip()
            if not value or re.search(r"\[|\]|https?://|\*\*|<[^>]+>",value):
                raise ValueError(f"Revisar texto de voz en línea {number}")
            spoken.append(" ".join(value.split()))
        elif kind in ("ACTOR","PAUSA"):
            # Preserve silence as a separate instruction, never as TTS text.
            actor=kind=="ACTOR"
            pending=pending or (actor and not value.startswith("PARODIA · "))
            match=re.search((r"Duración:\s*" if actor else "^")+r"(\d+(?:[.,]\d+)?)\s*s$",value)
            if not match or float(match[1].replace(",","."))<=0:
                raise ValueError(f"Duración pendiente en línea {number}")
            if not gaps or gaps[-1][0]!=len(spoken):
                gaps.append([len(spoken),0,[]])
            gaps[-1][1]+=float(match[1].replace(",","."))
            gaps[-1][2].append(f"{kind} L{number}")
    if pending or not spoken:
        raise ValueError("Falta FILTRO o locución")
    for index,seconds,labels in gaps:
        before=spoken[index-1][-55:] if index else "INICIO"
        after=spoken[index][:55] if index<len(spoken) else "FIN"
        print(f"{before} → {seconds:g} s previstos ({', '.join(labels)}) → {after}")
    return "\n\n".join(spoken)+"\n"

if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("guion",type=Path)
    mode=parser.add_mutually_exclusive_group()
    mode.add_argument("--txt",type=Path)
    mode.add_argument("--crear",type=Path)
    args=parser.parse_args()
    try:
        clean=parse(args.guion.read_text(encoding="utf-8-sig"))
        if args.txt and args.txt.read_text(encoding="utf-8-sig").split()!=clean.split():
            raise ValueError("El TXT difiere del guion. Revisa la versión o marcas de pausa.")
        if args.crear:
            with args.crear.open("x",encoding="utf-8") as output:
                output.write(clean)
        print("TXT coincide" if args.txt else "TXT creado" if args.crear else "Lectura completada")
    except (ValueError,OSError) as error:
        parser.error(str(error))
