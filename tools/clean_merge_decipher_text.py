from __future__ import annotations

import html
import re
from pathlib import Path

import wordninja


ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "decipher_ocr_pages"
OUT_TXT = ROOT / "decipher_anatomy_cleaned_merged.txt"
OUT_HTML = ROOT / "pdfs" / "decipher-anatomy-cleaned-text.html"


REPLACEMENTS = {
    "GENERALANATOMY": "GENERAL ANATOMY",
    "GENERALEMBRYOLOGY": "GENERAL EMBRYOLOGY",
    "BASICTISSUES": "BASIC TISSUES",
    "BONES&JOINTS": "BONES & JOINTS",
    "NERVOUSSYSTEM": "NERVOUS SYSTEM",
    "CARDIOVASCULARSYSTEM": "CARDIOVASCULAR SYSTEM",
    "SHORTESSAYS": "SHORT ESSAYS",
    "SHORTANSWERS": "SHORT ANSWERS",
    "LONGESSAYS": "LONG ESSAYS",
    "DRAWANDLABEL": "DRAW AND LABEL",
    "BLOODSUPPLY": "BLOOD SUPPLY",
    "OFBRAIN": "OF BRAIN",
    "WHITEMATTER": "WHITE MATTER",
    "Answerthefollowing": "Answer the following",
    "answerthefollowingquestions": "answer the following questions",
    "followingquestions": "following questions",
    "Onexamination": "On examination",
    "Withyour": "With your",
    "Whatisthe": "What is the",
    "Describethe": "Describe the",
    "Mentionthe": "Mention the",
    "Nametwo": "Name two",
    "Nameany": "Name any",
    "Givethe": "Give the",
    "Twosites": "Two sites",
    "Twosesamoid": "Two sesamoid",
    "Anytwo": "Any two",
    "Twoexamples": "Two examples",
    "Typesof": "Types of",
    "Formationof": "Formation of",
    "Formationand": "Formation and",
    "andfate": "and fate",
    "Developmentof": "Development of",
    "Stagesand": "Stages and",
    "Embryologicalbasis": "Embryological basis",
    "Chromosomalaberrations": "Chromosomal aberrations",
    "Graafianfollicle": "Graafian follicle",
    "Yolksac": "Yolk sac",
    "Neuraltube": "Neural tube",
    "Rightatrial": "Right atrial",
    "Interventricularseptum": "Interventricular septum",
    "Chorionicvilli": "Chorionic villi",
    "Dizygotictwins": "Dizygotic twins",
    "intraembryonic": "intraembryonic",
    "intra embryonic": "intraembryonic",
    "interatrialseptum": "interatrial septum",
    "primitivestreak": "primitive streak",
    "umbilicalcord": "umbilical cord",
    "epiphysis": "epiphysis",
    "Anteriorfontanelle": "Anterior fontanelle",
    "longbone": "long bone",
    "bonecells": "bone cells",
    "pivotjoint": "pivot joint",
    "bloodvessels": "blood vessels",
    "neuroglialcells": "neuroglial cells",
    "Typesofneuroglialcells": "Types of neuroglial cells",
    "ofblood": "of blood",
    "ofelastic": "of elastic",
    "ofoccurrence": "of occurrence",
    "sitesof": "sites of",
    "elasticcartilage": "elastic cartilage",
    "clinicalaspects": "clinical aspects",
    "embryonicmesoderm": "embryonic mesoderm",
    "Intra embryonicmesoderm": "Intraembryonic mesoderm",
    "neuro glial": "neuroglial",
    "lymphnodes": "lymph nodes",
    "anatomicalknowledge": "anatomical knowledge",
    "structureinvolved": "structure involved",
    "questionsrelated": "questions related",
    "Transversesection": "Transverse section",
    "Azygosvein": "Azygos vein",
    "hipjoint": "hip joint",
    "kneejoint": "knee joint",
    "Explainanatomicalbasis": "Explain anatomical basis",
    "externalfeatures": "external features",
    "thyroidgland": "thyroid gland",
    "Internalcapsule": "Internal capsule",
    "bloodvessel": "blood vessel",
    "thiscase": "this case",
    "oftendisplaceddownwards": "often displaced downwards",
    "rayofhis": "ray of his",
    "RADIALNERVE": "RADIAL NERVE",
    "Radialnerve": "Radial nerve",
    "Anatomicalbasis": "Anatomical basis",
    "Appliedanatomy": "Applied anatomy",
    "appliedaspects": "applied aspects",
    "questionsrelated": "questions related",
    "rayofhis": "ray of his",
    "ofsuperolateral": "of superolateral",
    "twofetalmembranes": "two fetal membranes",
    "karyotypingwith": "karyotyping with",
    "Mendelianinheritance": "Mendelian inheritance",
    "GENERALHISTOLOGY": "GENERAL HISTOLOGY",
    "Transitionalepithelium": "Transitional epithelium",
    "OPDwithtwosmallpalpablenodulesinherleft": "OPD with two small palpable nodules in her left",
    "mammarygland": "mammary gland",
    "DELTOIDAND": "DELTOID AND",
    "Intramuscularspacesofscapularregion": "Intramuscular spaces of scapular region",
    "causingthem": "causing them",
    "throughhand": "through hand",
    "Lumbricalsinthehand": "Lumbricals in the hand",
    "auscultationcrepswerenotedonbothsidesofthe": "auscultation creps were noted on both sides of the",
    "muscularinjectionintheglutealregiondeveloped": "muscular injection in the gluteal region developed",
    "andeversionoffoot": "and eversion of foot",
    "FRONTOFTHIGH": "FRONT OF THIGH",
    "Superomedialboundaryofpoplitealfossa": "Superomedial boundary of popliteal fossa",
    "retinaculumoflower": "retinaculum of lower",
    "andarterypassingdeeptoinferiorextensor": "and artery passing deep to inferior extensor",
    "yearoldladywasbroughttothecasuality": "year old lady was brought to the casualty",
    "theintracapsular": "the intracapsular",
    "Enumeratetheotherintracapsularstructuresof": "Enumerate the other intracapsular structures of",
    "twomusclesofintracapsularorigin": "two muscles of intracapsular origin",
    "ABDOMENANDPELVIS": "ABDOMEN AND PELVIS",
    "tboundariesofthecanal": "boundaries of the canal",
    "inferiorvenacavalopeninginthe": "inferior vena caval opening in the",
    "SPLEENAND": "SPLEEN AND",
    "supplyofextrahepaticbiliary": "supply of extrahepatic biliary",
    "oldmalepresentedtothecasualitywith": "old male presented to the casualty with",
    "siteswhere": "sites where",
    "therecould": "there could",
    "KIDNEYSAND": "KIDNEYS AND",
    "Rightsuprarenalgland": "Right suprarenal gland",
    "Branchesofinternaliliacartery": "Branches of internal iliac artery",
    "patientdepartmentwith": "patient department with",
    "RECTUMAND": "RECTUM AND",
    "Temporomandibularjoint": "Temporomandibular joint",
    "Writethesecretomotorpathwayofthe": "Write the secretomotor pathway of the",
    "Externalfeaturesandsecretomotorpathway": "External features and secretomotor pathway",
    "parotidgland": "parotid gland",
    "separatingthem": "separating them",
    "salivarygland": "salivary gland",
    "THYROIDGLAND": "THYROID GLAND",
    "Thyroidgland": "Thyroid gland",
    "FASCIASOFNECK": "FASCIAS OF NECK",
    "Mandibularnerve": "Mandibular nerve",
    "Softpalate": "Soft palate",
    "supplyonthesuperolateral": "supply on the superolateral",
    "Superolateralsurfaceofcerebral": "Superolateral surface of cerebral",
    "Superolateralsurfaceof": "Superolateral surface of",
    "Functionalareas": "Functional areas",
    "rdofspino": "rd of spino",
    "ofepiphysis": "of epiphysis",
    "ofbone": "of bone",
    "ofpivot": "of pivot",
    "oftwinning": "of twinning",
    "ofplacenta": "of placenta",
    "ofimplantation": "of implantation",
    "ofprimitivestreak": "of primitive streak",
    "ofumbilicalcord": "of umbilical cord",
    "offertilisation": "of fertilisation",
    "of intraembryonic": "of intraembryonic",
    "ofupperlimb": "of upper limb",
    "upperlimb": "upper limb",
    "lowerlimb": "lower limb",
    "brachialartery": "brachial artery",
    "brachialplexus": "brachial plexus",
    "Brachialplexus": "Brachial plexus",
    "Axillarynerve": "Axillary nerve",
    "cubitalfossa": "cubital fossa",
    "median cubitalvein": "median cubital vein",
    "Extensorretinaculum": "Extensor retinaculum",
    "Posteriorinterosseous": "Posterior interosseous",
    "Flexorretinaculum": "Flexor retinaculum",
    "Carpometacarpaljoint": "Carpometacarpal joint",
    "Palmarfascialspaces": "Palmar fascial spaces",
    "palmararch": "palmar arch",
    "clawhand": "claw hand",
    "basisof": "basis of",
    "nerveinhand": "nerve in hand",
    "nerveinthiscase": "nerve in this case",
    "origintothisnerveandwhichother": "origin to this nerve and which other",
    "nerves arisefrom thispart": "nerves arise from this part",
    "Givethemotordistributionandcutaneous": "Give the motor distribution and cutaneous",
    "Clinicalimportance": "Clinical importance",
    "Sectionthroughmiddleofarm": "Section through middle of arm",
    "Threesuperficialveinsof": "Three superficial veins of",
    "Veinpresentontheroofof": "Vein present on the roof of",
    "anyfourbranchesof": "any four branches of",
    "themusclesinvolved": "the muscles involved",
    "eachmovement": "each movement",
    "atthewrist": "at the wrist",
    "Radio-ulnarjoints": "Radio-ulnar joints",
    "themusclessupplied": "the muscles supplied",
    "byulnarnerveinthe": "by ulnar nerve in the",
    "anditsclinical": "and its clinical",
    "areasof": "areas of",
    "supero-lateralsurface": "superolateral surface",
    "superolateralsurface": "superolateral surface",
    "Cerebralhemisphere": "cerebral hemisphere",
    "Lateralsulcus": "Lateral sulcus",
    "Precentralgyrus": "Precentral gyrus",
    "Visualcortex": "Visual cortex",
    "Sulci and gyriof": "Sulci and gyri of",
    "Nametwocompletesulci": "Name two complete sulci",
    "Formationandbranchesofcicleofwillis": "Formation and branches of circle of Willis",
    "Circulousarterioses": "Circulus arteriosus",
    "andvenous": "and venous",
    "Bloodsupplyof": "Blood supply of",
    "medialsurface": "medial surface",
    "inferiorsurface": "inferior surface",
    "5years": "5 years",
    "hisright": "his right",
    "rightsided": "right sided",
    "lumbarpuncture": "lumbar puncture",
    "fourthventricle": "fourth ventricle",
    "Twofeatures": "Two features",
    "inthefloor": "in the floor",
    "inferiorhorn": "inferior horn",
    "lateralventricle": "lateral ventricle",
    "nervein": "nerve in",
    "thebrachial": "the brachial",
    "plexusgives": "plexus gives",
    "originto": "origin to",
    "thisnerve": "this nerve",
    "whichother": "which other",
    "arisefrom": "arise from",
    "thispart": "this part",
    "motordistribution": "motor distribution",
    "cutaneousbranches": "cutaneous branches",
}


KNOWN_WORDS = {
    "abdomen", "abdominal", "anatomy", "anatomical", "artery", "arterial",
    "blastocyst", "brachial", "cartilage", "cerebral", "cerebrum", "chorionic",
    "clinical", "clitoris", "correlation", "cutaneous", "diaphragm", "drainage",
    "embryology", "embryological", "epiphysis", "fertilisation", "follicle",
    "fontanelle", "forearm", "graafian", "hemisphere", "implantation", "inguinal",
    "interatrial", "interosseous", "interventricular", "intraembryonic", "joint",
    "lumbar", "mesoderm", "neural", "neuroglia", "neuroglial", "notochord",
    "occurrence", "periosteum", "placenta", "plexus", "primitive", "retinaculum",
    "sarcomere", "septum", "sesamoid", "superolateral", "synovial", "thymus",
    "umbilical", "ventricle", "venous", "villi", "yolk", "sulci",
}


def preserve_case(original: str, parts: list[str]) -> str:
    if original.isupper():
        return " ".join(part.upper() for part in parts)
    if original[:1].isupper():
        parts[0] = parts[0].capitalize()
    return " ".join(parts)


def split_fused_token(match: re.Match[str]) -> str:
    token = match.group(0)
    low = token.lower()
    if low in KNOWN_WORDS or len(token) < 8 or token.isupper():
        return token
    parts = wordninja.split(low)
    if len(parts) <= 1:
        return token
    if any(len(part) == 1 and part not in {"a", "i"} for part in parts):
        return token
    connector_words = {
        "a", "of", "the", "and", "in", "on", "with", "to", "from", "for", "by", "at", "or",
        "this", "that", "these", "those", "was", "were", "is", "are", "had", "has", "have",
        "his", "her", "their", "into", "under", "over",
    }
    if not any(part in connector_words for part in parts):
        return token
    # Only accept conservative splits with ordinary-sized chunks.
    if max(len(part) for part in parts) > 15:
        return token
    return preserve_case(token, parts)


def clean_text(text: str) -> str:
    text = text.replace("Â·", "•")
    for old, new in sorted(REPLACEMENTS.items(), key=lambda item: len(item[0]), reverse=True):
        text = text.replace(old, new)
    text = re.sub(r"(?<=[a-z])(?=[A-Z])", " ", text)
    text = re.sub(r"(?<=[A-Za-z])(?=\d)", " ", text)
    text = re.sub(r"(?<=\d)(?=[A-Za-z])", " ", text)
    text = re.sub(r"(?<=[a-z])\.(?=[A-Z])", ". ", text)
    text = re.sub(r"(?<=[A-Za-z]),(?=[A-Za-z])", ", ", text)
    text = re.sub(r"[A-Za-z][A-Za-z'-]{7,}", split_fused_token, text)
    text = re.sub(r" {2,}", " ", text)
    text = re.sub(r"\s+\|", " |", text)
    text = re.sub(r"\|\s+", "| ", text)
    return text


def read_pages() -> list[tuple[str, str]]:
    pages = []
    for path in sorted(SRC.glob("page_*.txt")):
        pages.append((path.stem, clean_text(path.read_text(encoding="utf-8", errors="replace"))))
    return pages


def write_merged_text(pages: list[tuple[str, str]]) -> None:
    chunks = []
    for name, text in pages:
        chunks.append(f"===== {name.upper()} =====\n{text.strip()}\n")
    OUT_TXT.write_text("\n".join(chunks), encoding="utf-8")


def write_html(pages: list[tuple[str, str]]) -> None:
    OUT_HTML.parent.mkdir(exist_ok=True)
    body = []
    for name, text in pages:
        body.append(f"<section><h2>{html.escape(name.replace('_', ' ').title())}</h2><pre>{html.escape(text.strip())}</pre></section>")
    doc = f"""<!doctype html>
<html>
<head>
<meta charset="utf-8">
<title>Decipher Anatomy Cleaned Text</title>
<style>
@page {{ size: A4; margin: 14mm; }}
body {{ font-family: Arial, sans-serif; color: #111; }}
section {{ break-after: page; }}
h2 {{ margin: 0 0 5mm; font-size: 14pt; }}
pre {{
  margin: 0;
  white-space: pre-wrap;
  font-family: "Courier New", monospace;
  font-size: 8.5pt;
  line-height: 1.28;
}}
</style>
</head>
<body>
{''.join(body)}
</body>
</html>"""
    OUT_HTML.write_text(doc, encoding="utf-8")


def main() -> None:
    pages = read_pages()
    write_merged_text(pages)
    write_html(pages)
    print(OUT_TXT)
    print(OUT_HTML)


if __name__ == "__main__":
    main()
