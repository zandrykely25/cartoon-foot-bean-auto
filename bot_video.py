import os
import json
import random
import asyncio
import subprocess
import urllib.parse
import requests
import edge_tts
from PIL import Image, ImageDraw, ImageFont
import imageio_ffmpeg
os.makedirs("/tmp/bin", exist_ok=True)
if not os.path.exists("/tmp/bin/ffmpeg"):
    os.symlink(imageio_ffmpeg.get_ffmpeg_exe(), "/tmp/bin/ffmpeg")
os.environ["PATH"] = "/tmp/bin" + os.pathsep + os.environ["PATH"]
PAGE_ID = os.environ.get("FB_COMEDIE_PAGE_ID")
PAGE_TOKEN = os.environ.get("FB_COMEDIE_PAGE_TOKEN")
FICHIER_MEMOIRE = "videos_vues.json"
VOIX = {
    "P1": {"voix": "fr-FR-HenriNeural", "rate": "+5%", "pitch": "+0Hz", "couleur": "yellow"},
    "P2": {"voix": "fr-FR-DeniseNeural", "rate": "+8%", "pitch": "+4Hz", "couleur": "cyan"},
    "P3": {"voix": "fr-FR-RemyMultilingualNeural", "rate": "+6%", "pitch": "-4Hz", "couleur": "white"},
}

THEMES_IA = [
    {"categorie": "foot", "sujet": "une parodie délirante dans un vestiaire avant un match décisif avec un coach colérique, un joueur star capricieux et un remplaçant maladroit"},
    {"categorie": "foot", "sujet": "un match de football fou où l'arbitre utilise la VAR et son sifflet pour des détails totalement ridicules"},
    {"categorie": "foot", "sujet": "une négociation de transfert mercato absurde entre un président de club radin, une star du foot et son agent"},
    {"categorie": "foot", "sujet": "une conférence de presse de football hilarante où un entraîneur invente des excuses incroyables après un but gag"},
    {"categorie": "vie", "sujet": "une scène comique à la maison quand le Wi-Fi coupe pendant 5 secondes et que toute la famille panique"},
    {"categorie": "vie", "sujet": "un quiproquo absurde chez le médecin ou à l'hôpital pour un bobo minuscule transformé en drame"},
    {"categorie": "vie", "sujet": "une scène hilarante dans un taxi ou un bus bondé avec un chauffeur philosophe et deux passagers pressés"},
    {"categorie": "vie", "sujet": "une dispute comique au restaurant ou au supermarché à cause d'une addition ou d'une promotion ridicule"},
    {"categorie": "vie", "sujet": "un contrôle de police ou un examen de permis de conduire complètement catastrophique mais très drôle"},
    {"categorie": "vie", "sujet": "une scène comique à l'école ou au bureau entre un élève ou employé très paresseux et un responsable à bout de nerfs"}
]

SKETCHS_SECOURS = [
    {
        "categorie": "foot",
        "titre": "L'arbitre, le plongeon et la VAR au ralenti ! 😂⚽",
        "hashtags": "#Football #HumourFoot #CartoonFootAndBean #Comedie #ReelsFR",
        "scenes": [
            {"locuteur": "P1", "sfx": "sifflet", "texte": "Monsieur l'arbitre, il m'a à peine effleuré le lacet et il crie comme s'il avait perdu une jambe !", "prompt": "2D funny cartoon caricature football defender angry big head, stadium background, comic style, flat colors"},
            {"locuteur": "P3", "sfx": "choc", "texte": "Aïe ! Mon tibia ! Appelez une ambulance, j'ai vu toute ma carrière défiler devant mes yeux !", "prompt": "2D funny cartoon caricature football striker rolling on grass exaggerating pain, comic style, big head"},
            {"locuteur": "P2", "sfx": "alerte", "texte": "Attendez, je regarde la VAR. D'après la caméra satellite, c'est juste un moustique qui t'a piqué !", "prompt": "2D funny cartoon caricature football referee looking at VAR screen shocked, big head, comic style"},
            {"locuteur": "P1", "sfx": "aucun", "texte": "Carton jaune pour simulation de piqûre d'insecte, monsieur l'arbitre !", "prompt": "2D funny cartoon caricature football player laughing pointing finger, stadium, comic art"},
            {"locuteur": "P3", "sfx": "choc", "texte": "Finalement ça va beaucoup mieux, je peux tirer le penalty maintenant !", "prompt": "2D funny cartoon caricature football player standing up smiling innocently, comic style"},
            {"locuteur": "P2", "sfx": "sifflet", "texte": "Carton rouge ! Et tu iras soigner ta piqûre directement aux vestiaires !", "prompt": "2D funny cartoon caricature referee showing huge red card angrily, dramatic comic background"}
        ]
    }
]

def creer_effets_sonores(duree_totale, est_foot):
    # 1. Sifflet d'arbitre (double trille aigu)
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi",
        "-i", "aevalsrc='0.35*sin(2*PI*(2850+90*sin(2*PI*38*t))*t)*exp(-2.5*t)':d=0.65",
        "sfx_sifflet.wav"
    ], check=True)

    # 2. Son de choc / impact comique (descente grave + rebond)
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi",
        "-i", "aevalsrc='0.55*sin(2*PI*(220*exp(-5*t)+45)*t)*exp(-4*t)':d=0.55",
        "sfx_choc.wav"
    ], check=True)

    # 3. Bip VAR / Alerte comique
    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi",
        "-i", "aevalsrc='0.3*sin(2*PI*980*t)*(lt(mod(t,0.22),0.11))':d=0.5",
        "sfx_alerte.wav"
    ], check=True)

    # 4. Musique de fond comique légère + ambiance foule si football
    if est_foot:
        expr_fond = (
            "0.045*sin(2*PI*(261.6+65*floor(mod(t*4,4)))*t)*(0.5+0.5*sin(2*PI*4*t))"
            "+0.025*(random(0)*2-1)*(0.7+0.3*sin(2*PI*0.4*t))"
        )
    else:
        expr_fond = (
            "0.05*sin(2*PI*(293.6+73*floor(mod(t*4,4)))*t)*(0.5+0.5*sin(2*PI*4*t))"
        )

    subprocess.run([
        "ffmpeg", "-y", "-f", "lavfi",
        "-i", f"aevalsrc='{expr_fond}':d={duree_totale + 1.0}",
        "fond_sonore.wav"
    ], check=True)
def charger_memoire():
    if os.path.exists(FICHIER_MEMOIRE):
        try:
            with open(FICHIER_MEMOIRE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def sauvegarder_memoire(liste_titres):
    with open(FICHIER_MEMOIRE, "w", encoding="utf-8") as f:
        json.dump(liste_titres[-100:], f, indent=2, ensure_ascii=False)

def charger_stars_foot():
    if os.path.exists("foot_stars.json"):
        try:
            with open("foot_stars.json", "r", encoding="utf-8") as f:
                return json.load(f).get("equipes", {})
        except Exception:
            pass
    return {}

def preparer_duel_foot(categorie):
    if categorie != "foot":
        return ""
    equipes = charger_stars_foot()
    if len(equipes) < 2:
        return ""
    noms = random.sample(list(equipes.keys()), 2)
    eq1 = equipes[noms[0]]
    eq2 = equipes[noms[1]]
    star1 = random.choice(eq1["stars"])
    star2 = random.choice(eq2["stars"])
    return (
        f"Duel comique entre {noms[0]} et {noms[1]}. "
        f"Perso 1: {star1}, maillot {eq1['maillot']}. "
        f"Perso 2: {star2}, maillot {eq2['maillot']}. "
        f"Style: grotesque caricature Body Animation, giant head."
    )

def generer_sketch_ia(historique_titres):
    choix_theme = random.choice(THEMES_IA)
    eviter = ", ".join(historique_titres[-12:]) if historique_titres else "aucun"
    duel = preparer_duel_foot(choix_theme["categorie"])
    consigne = (
        "Scenariste dessin anime comique francais style Body Animation. "
        f"Theme: {choix_theme['sujet']}. {duel} "
        f"Eviter ces titres: {eviter}. "
        "Reponds UNIQUEMENT en JSON valide avec les cles: "
        "categorie, titre, hashtags, et scenes (liste de 7 objets avec "
        "locuteur P1 ou P2 ou P3, sfx sifflet ou choc ou alerte ou aucun, "
        "texte en francais de 18 mots, prompt caricature en anglais)."
    )

    url_ia = "https://text." + "pollinations.ai/"
    try:
        r = requests.post(
            url_ia,
            json={
                "messages": [{"role": "user", "content": consigne}],
                "model": "openai",
                "seed": random.randint(1, 999999),
                "jsonMode": True
            },
            timeout=60
        )
        if r.status_code == 200:
            contenu = r.text.strip()
            if "```json" in contenu:
                contenu = contenu.split("```json")[1].split("```")[0].strip()
            elif "```" in contenu:
                contenu = contenu.split("```")[1].split("```")[0].strip()

            data = json.loads(contenu)
            if "titre" in data and "scenes" in data and len(data["scenes"]) >= 5:
                data["categorie"] = choix_theme["categorie"]
                for s in data["scenes"]:
                    if s.get("locuteur") not in VOIX:
                        s["locuteur"] = random.choice(["P1", "P2", "P3"])
                    if s.get("sfx") not in ["sifflet", "choc", "alerte", "aucun"]:
                        s["sfx"] = "aucun"
                print("Nouveau sketch IA généré :", data["titre"])
                return data
    except Exception as e:
        print("Bascule sur sketch de secours :", e)

    return random.choice(SKETCHS_SECOURS)

async def generer_audio(texte, voix_cfg, fichier_sortie):
    communicate = edge_tts.Communicate(
        texte,
        voix_cfg["voix"],
        rate=voix_cfg["rate"],
        pitch=voix_cfg["pitch"]
    )
    await communicate.save(fichier_sortie)

def mixer_voix_et_sfx(voix_wav, sfx_type, audio_final):
    fichiers_sfx = {
        "sifflet": "sfx_sifflet.wav",
        "choc": "sfx_choc.wav",
        "alerte": "sfx_alerte.wav"
    }
    if sfx_type in fichiers_sfx and os.path.exists(fichiers_sfx[sfx_type]):
        cmd = [
            "ffmpeg", "-y",
            "-i", fichiers_sfx[sfx_type],
            "-i", voix_wav,
            "-filter_complex", "[0:a][1:a]concat=n=2:v=0:a=1[out]",
            "-map", "[out]", audio_final
        ]
        subprocess.run(cmd, check=True)
    else:
        os.replace(voix_wav, audio_final)

def obtenir_duree_audio(fichier_audio):
    import re
    res = subprocess.run(["ffmpeg", "-i", fichier_audio], capture_output=True, text=True)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+\.\d+)", res.stderr)
    if m:
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
    return 5.0

def telecharger_image(prompt, index, fichier_sortie):
    prompt_complet = f"{prompt}, 2D funny cartoon caricature, expressive big head, vibrant colors, no text"
    prompt_encode = urllib.parse.quote(prompt_complet)
    seed = random.randint(1, 999999)
    url = "https://image." + "pollinations.ai/prompt/" + f"{prompt_encode}?width=1080&height=1920&nologo=true&seed={seed}"
    try:
        r = requests.get(url, timeout=45)
        if r.status_code == 200 and len(r.content) > 5000:
            with open(fichier_sortie, "wb") as f:
                f.write(r.content)
            return
    except Exception as e:
        print(f"Fallback image scene {index}: {e}")

    couleurs = [(41, 128, 185), (39, 174, 96), (142, 68, 173), (211, 84, 0)]
    img = Image.new("RGB", (1080, 1920), couleurs[index % len(couleurs)])
    img.save(fichier_sortie)

def incruster_sous_titres(image_entree, image_sortie, texte, couleur_texte):
    img = Image.open(image_entree).convert("RGBA").resize((1080, 1920))
    calque = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(calque)

    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 54)
    except Exception:
        font = ImageFont.load_default()

    mots = texte.split()
    lignes = []
    ligne_courante = ""
    for mot in mots:
        test = f"{ligne_courante} {mot}".strip()
        if len(test) <= 28:
            ligne_courante = test
        else:
            lignes.append(ligne_courante)
            ligne_courante = mot
    if ligne_courante:
        lignes.append(ligne_courante)

    hauteur_bloc = len(lignes) * 72 + 50
    y_debut = 1320
    draw.rounded_rectangle(
        [(60, y_debut - 25), (1020, y_debut + hauteur_bloc)],
        radius=30,
        fill=(0, 0, 0, 190)
    )

    for idx, ligne in enumerate(lignes):
        bbox = draw.textbbox((0, 0), ligne, font=font)
        largeur = bbox[2] - bbox[0]
        x = (1080 - largeur) // 2
        y = y_debut + idx * 72
        draw.text((x + 3, y + 3), ligne, font=font, fill=(0, 0, 0, 255))
        draw.text((x, y), ligne, font=font, fill=couleur_texte)

    finale = Image.alpha_composite(img, calque).convert("RGB")
    finale.save(image_sortie, quality=95)

def monter_scene(image_path, audio_path, duree, index, clip_sortie):
    duree_clip = duree + 0.3
    filtre = (
        "scale=1160:2062,"
        "crop=1080:1920:'40+35*sin(t*1.5)':'70+50*cos(t*1.2)'"
    )
    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-t", str(duree_clip), "-i", image_path,
        "-i", audio_path,
        "-vf", filtre,
        "-r", "24",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast",
        "-c:a", "aac", "-ar", "44100", "-ac", "2", "-b:a", "128k",
        "-shortest", clip_sortie
    ]
    subprocess.run(cmd, check=True)

def assembler_video(clips, video_finale):
    with open("liste_clips.txt", "w", encoding="utf-8") as f:
        for c in clips:
            f.write(f"file '{c}'\n")

    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", "liste_clips.txt",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast",
        "-c:a", "aac", "-b:a", "128k",
        "video_brute.mp4"
    ], check=True)

    subprocess.run([
        "ffmpeg", "-y",
        "-i", "video_brute.mp4",
        "-i", "fond_sonore.wav",
        "-filter_complex", "[0:a][1:a]amix=inputs=2:duration=first:dropout_transition=2[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
        video_finale
    ], check=True)

def publier_facebook(video_path, titre, description):
    if not PAGE_ID or not PAGE_TOKEN:
        raise ValueError("Secrets FB_COMEDIE_PAGE_ID ou FB_COMEDIE_PAGE_TOKEN manquants.")

    url = "https://graph-video." + "facebook" + f".com/v21.0/{PAGE_ID}/videos"
    with open(video_path, "rb") as f:
        files = {"source": f}
        data = {
            "access_token": PAGE_TOKEN,
            "title": titre,
            "description": description
        }
        r = requests.post(url, data=data, files=files, timeout=180)
        print("Reponse Facebook :", r.status_code, r.text)
        r.raise_for_status()

async def main():
    historique = charger_memoire()
    sketch = generer_sketch_ia(historique)
    est_foot = (sketch.get("categorie") == "foot")
    creer_effets_sonores(95.0, est_foot)

    clips = []
    for i, scene in enumerate(sketch["scenes"]):
        voix_cfg = VOIX[scene["locuteur"]]
        voix_brute = f"voix_{i}.mp3"
        audio_file = f"audio_{i}.mp3"
        raw_img = f"raw_{i}.jpg"
        sub_img = f"sub_{i}.jpg"
        clip_file = f"clip_{i}.mp4"

        texte_scene = scene.get("texte") or scene.get("text") or scene.get("dialogue") or "Incroyable !"
        prompt_scene = scene.get("prompt") or scene.get("image") or scene.get("description") or "funny cartoon caricature scene"
        await generer_audio(texte_scene, voix_cfg, voix_brute)
        mixer_voix_et_sfx(voix_brute, scene.get("sfx", "aucun"), audio_file)
        duree = obtenir_duree_audio(audio_file)
        telecharger_image(prompt_scene, i, raw_img)
        incruster_sous_titres(raw_img, sub_img, texte_scene, voix_cfg["couleur"])
        monter_scene(sub_img, audio_file, duree, i, clip_file)
        clips.append(clip_file)

    video_finale = "sketch_final.mp4"
    assembler_video(clips, video_finale)

    hashtags = sketch.get("hashtags", "#Humour #CartoonFootAndBean #Comedie #ReelsFR")
    description = f"{sketch['titre']}\n\n{hashtags}"
    publier_facebook(video_finale, sketch["titre"], description)

    historique.append(sketch["titre"])
    sauvegarder_memoire(historique)
    print("Publication terminee avec succes !")

if __name__ == "__main__":
    asyncio.run(main())
    
