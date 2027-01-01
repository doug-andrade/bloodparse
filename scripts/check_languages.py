#!/usr/bin/env python3
"""Checks that ./bp finds the language of scans by itself, with Tesseract's real data. usage: check_languages.py [FOLDER]

Draws a page of text in each of several languages, has ./bp read it without saying which it is, and counts the words that come out right.
Then does the same without a connection, where a warning has to name the language, and with --ocr-language, which always wins.
Also reads pages after a Japanese one, which mustn't change them (tesseract_languages.patch).
FOLDER keeps the language data, about 150 MB, which ./bp downloads there; the folder that ./bp uses itself if not given.
Needs Pillow, and fonts for these languages, which fc-match finds, so don't run it with without_mac_fonts.sh. A language without a font is
left out, and said so. Without a font for any it fails."""
import concurrent.futures, json, os, pathlib, random, re, shutil, subprocess, sys, tempfile

from PIL import Image, ImageDraw, ImageFont

ROOT = pathlib.Path(__file__).resolve().parent.parent
lib = str(ROOT / "vendor/lib")
IS_MAC = sys.platform == "darwin"
OWN_FOLDER = "~/Library/Application Support/tesseract-rs/tessdata" if IS_MAC else "~/.tesseract-rs/tessdata"
env = os.environ | {"LD_LIBRARY_PATH": lib, "DYLD_LIBRARY_PATH": lib}
# What ./bp has to call it, the language for the font, and the text
PAGES = [
    ("eng", "en", "The council has decided at the meeting on Monday that the work at the school will begin in May and not in the autumn as it was planned."),
    ("fra", "fr", "Le conseil a décidé lors de la réunion de lundi que les travaux de l'école vont commencer en mai et non pas à l'automne, comme il était prévu."),
    ("deu", "de", "Die Gemeinde hat in der Sitzung vom Montag beschlossen, dass die Arbeiten an der Schule im Mai beginnen und nicht wie geplant im Herbst."),
    ("pol", "pl", "Rada zdecydowała na posiedzeniu w poniedziałek, że prace w szkole rozpoczną się w maju, a nie jesienią, jak było to wcześniej planowane przez miasto."),
    ("rus", "ru", "Совет решил на заседании в понедельник, что работы в школе начнутся в мае, а не осенью, как это было запланировано."),
    ("ukr", "uk", "Рада вирішила на засіданні в понеділок, що роботи в школі почнуться у травні, а не восени, як це було заплановано. Про це йдеться у звіті міста."),
    ("ell", "el", "Το συμβούλιο αποφάσισε στη συνεδρίαση της Δευτέρας ότι οι εργασίες στο σχολείο θα αρχίσουν τον Μάιο και όχι το φθινόπωρο."),
    ("tha", "th", "สภาเมืองได้ตัดสินใจในการประชุมเมื่อวันจันทร์ว่างานที่โรงเรียนจะเริ่มในเดือนพฤษภาคม"),
    ("jpn", "ja", "市議会は月曜日の会議で、学校の工事を秋ではなく五月に始めることを決めました。費用は市が支払います。"),
    ("chi_sim", "zh-cn", "市政府在星期一的会议上决定，学校的工程将于五月开始，而不是原来计划的秋天。费用由市政府支付。"),
]


def font_for(language, text):
    found = subprocess.run(["fc-match", "-f", "%{file}\n%{charset}", f":lang={language}"], capture_output=True, text=True).stdout.split("\n")
    has = [[int(n, 16) for n in (r.split("-") * 2)[:2]] for r in found[1].split()] if len(found) > 1 else []
    return found[0] if all(any(a <= ord(c) <= b for a, b in has) for c in text if c.isalpha()) and has else None


def draw(text, font, file):
    page = Image.new("L", (1240, 1754), 255)
    pen, letters, y, line = ImageDraw.Draw(page), ImageFont.truetype(font, 34), 150, ""
    parts = re.findall(r"\S+\s*", text * 3) if " " in text else list(text * 3)
    for part in parts + [None]:
        if part is None or pen.textlength(line + part, font=letters) > 1000:
            pen.text((120, y), line, fill=0, font=letters)
            y, line = y + 62, ""
        line += part or ""
    page.save(file, dpi=(150, 150))


def scatter(text, font, seed):
    """A page such as a map, with words here and there, some from top to bottom. What Japanese data sets changes how it is cut into lines."""
    page, chance, words = Image.new("L", (1240, 1754), 255), random.Random(seed), text.split()
    pen = ImageDraw.Draw(page)
    for k in range(70):
        x, y, size = chance.randrange(60, 1000), chance.randrange(60, 1650), chance.choice((20, 26, 34, 50))
        some, letters = " ".join(chance.choice(words) for _ in range(chance.randrange(1, 4))), ImageFont.truetype(font, size)
        if k % 5 == 0:
            for i, c in enumerate(some[:12]):
                pen.text((x, y + i * size), c, fill=0, font=letters)
        elif k % 5 == 1:
            pen.ellipse((x, y, x + 300, y + 200), outline=0, width=2)
        else:
            pen.text((x, y), some, fill=0, font=letters)
    return page


def read(file, *options):
    p = subprocess.run([ROOT / "bp", "parse", file, *options], capture_output=True, text=True, env=env, timeout=600)
    return p.stdout, p.stderr


def without_connection():
    """What to put before a command so that it reaches no network, or None if that can't be had here."""
    way = ["sandbox-exec", "-p", "(version 1)(allow default)(deny network*)"] if IS_MAC else ["unshare", "-rn"]
    return way if shutil.which(way[0]) and subprocess.run([*way, "true"], capture_output=True).returncode == 0 else None


def share_right(text, got):
    """Of the words of `text`, or of its letters where it has no spaces, those in `got`."""
    own = re.findall(r"\w+", text) if text.count(" ") > 3 else [c for c in text if c.isalpha()]
    there = set(re.findall(r"\w+", got)) if text.count(" ") > 3 else set(got)
    return sum(w in there for w in own) / len(own)


def main():
    data = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else OWN_FOLDER).expanduser()
    bad, read_well = [], 0
    with tempfile.TemporaryDirectory() as folder, concurrent.futures.ThreadPoolExecutor(max(1, (os.cpu_count() or 2) // 2)) as pool:
        folder = pathlib.Path(folder)

        def check(page):
            name, language, text = page
            font = font_for(language, text)
            if font is None:
                return f"{name}: left out, no font", None
            file = folder / f"{name}.png"
            draw(text, font, file)
            got, said = read(file, "--tessdata-path", data)
            found = re.findall(r"OCR read page 1 as .* \((\w+)\)", said) or ["eng"]
            right = share_right(text, got)
            return f"{name}: read as {found[0]}, {right:.0%} right", found == [name] and right >= 0.9
        for line, is_good in pool.map(check, PAGES):
            print(line)
            read_well += is_good is True
            if is_good is False:
                bad.append(line)

        font = font_for(*PAGES[0][1:])
        if font and (folder / "jpn.png").exists():
            maps = [scatter(PAGES[0][2], font, seed) for seed in range(2, 8)]
            maps[0].save(folder / "maps.pdf", resolution=150, save_all=True, append_images=maps[1:])
            Image.open(folder / "jpn.png").save(folder / "after.pdf", resolution=150, save_all=True, append_images=maps)
            alone, after = (json.loads(read(folder / f"{name}.pdf", "--tessdata-path", data, "--format", "json", "--num-workers", "1")[0])["pages"]
                            for name in ("maps", "after"))
            changed = sum(a["text"] != b["text"] for a, b in zip(alone, after[1:]))
            print(f"after a Japanese page: {changed} of {len(alone)} pages changed")
            if changed or len(after) != len(alone) + 1:
                bad.append("a Japanese page changes those after it")

        # without a connection: what is there already is English and the data that tells scripts apart
        (folder / "few").mkdir()
        for name in ("eng", "osd"):
            (folder / "few" / f"{name}.traineddata").symlink_to(data / f"{name}.traineddata")
        env.update(dict.fromkeys(("https_proxy", "HTTPS_PROXY", "http_proxy", "HTTP_PROXY"), "http://127.0.0.1:9"))
        offline = without_connection()
        for name, language in (("deu", "German"), ("rus", "Russian")):
            if offline is None or not (folder / f"{name}.png").exists():
                print(f"{name} without a connection: left out")
                continue
            p = subprocess.run([*offline, ROOT / "bp", "parse", folder / f"{name}.png", "--tessdata-path", folder / "few"],
                               capture_output=True, text=True, env=env, timeout=600)
            is_good = p.returncode == 0 and f"{language} ({name})" in p.stderr and "read as English" in p.stderr and p.stdout.strip() != ""
            print(f"{name} without a connection: {'a warning, and the English reading' if is_good else p.stderr}")
            if not is_good:
                bad.append(name)
        said = read(folder / "deu.png", "--tessdata-path", data, "--ocr-language", "eng")[1] if (folder / "deu.png").exists() else ""
        if " as German" in said:
            bad.append("--ocr-language eng doesn't win")
    if not read_well and not bad:
        print("nothing was tested, as there is no font for any of the languages")
        return True
    print(f"{len(bad)} faults" if bad else "all as they should be")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
