import os
import json
import random
import asyncio
import subprocess
import urllib.parse
import requests
import edge_tts
from PIL import Image, ImageDraw, ImageFont

PAGE_ID = os.environ.get("FB_COMEDIE_PAGE_ID")
PAGE_TOKEN = os.environ.get("FB_COMEDIE_PAGE_TOKEN")
FICHIER_MEMOIRE = "videos_vues.json"

VOIX = {
    "P1": {"voix": "fr-FR-HenriNeural", "rate": "+5%", "pitch": "+0Hz", "couleur": "yellow"},
    "P2": {"voix": "fr-FR-DeniseNeural", "rate": "+8%", "pitch": "+4Hz", "couleur": "cyan"},
    "P3": {"voix": "fr-FR-RemyMultilingualNeural", "rate": "+6%", "pitch": "-4Hz", "couleur": "white"},
}

SKETCHS = [
    {
        "id": "foot_var_penalty",
        "titre": "L'arbitre, le capitaine et la VAR au ralenti ! 😂⚽",
        "hashtags": "#Football #HumourFoot #CartoonFootAndBean #Comedie #ReelsFR",
        "scenes": [
            {"locuteur": "P1", "texte": "Monsieur l'arbitre, il m'a à peine effleuré le lacet et il crie comme s'il avait perdu une jambe !", "prompt": "2D funny cartoon caricature football defender angry big head, stadium background, comic style, flat colors"},
            {"locuteur": "P3", "texte": "Aïe ! Mon tibia ! Mon genou ! Appelez une ambulance, j'ai vu ma carrière défiler devant mes yeux !", "prompt": "2D funny cartoon caricature football striker rolling on grass exaggerating pain, comic style, big head"},
            {"locuteur": "P2", "texte": "Attendez les gars, je regarde l'écran de la VAR. D'après la caméra satellite, c'est un moustique qui t'a piqué !", "prompt": "2D funny cartoon caricature football referee looking at VAR screen shocked, big head, comic style"},
            {"locuteur": "P1", "texte": "Quoi ? Carton jaune pour simulation de piqûre d'insecte, monsieur l'arbitre !", "prompt": "2D funny cartoon caricature football player laughing pointing finger, stadium, comic art"},
            {"locuteur": "P3", "texte": "Finalement ça va mieux, je peux tirer le penalty maintenant !", "prompt": "2D funny cartoon caricature football player standing up smiling innocently, comic style"},
            {"locuteur": "P2", "texte": "Carton rouge ! Et tu iras soigner ta piqûre directement aux vestiaires !", "prompt": "2D funny cartoon caricature referee showing huge red card angrily, dramatic comic background"},
        ]
    },
    {
        "id": "foot_mercato_salaire",
        "titre": "Quand un joueur négocie son salaire au mercato 💸⚽",
        "hashtags": "#Mercato #FootHumour #CartoonFootAndBean #Drole #Animation",
        "scenes": [
            {"locuteur": "P3", "texte": "Président, j'ai marqué deux buts cette saison, je mérite au moins cinq cent mille euros par semaine !", "prompt": "2D funny cartoon caricature football star wearing sunglasses and gold chain in office, comic style"},
            {"locuteur": "P1", "texte": "Cinq cent mille ? L'un de tes deux buts était contre ton propre camp en finale de coupe !", "prompt": "2D funny cartoon caricature club president stressed sweating at desk, big head, comic art"},
            {"locuteur": "P2", "texte": "Monsieur le président, son agent demande aussi un jet privé pour aller chercher sa baguette le matin.", "prompt": "2D funny cartoon caricature secretary holding long contract paper looking shocked, comic style"},
            {"locuteur": "P3", "texte": "C'est une question d'équilibre mental ! Si je marche jusqu'à la boulangerie, je risque une crampe.", "prompt": "2D funny cartoon caricature arrogant football player relaxing on sofa, comic style"},
            {"locuteur": "P1", "texte": "J'ai une meilleure offre : on te paie au nombre de passes réussies vers l'avant.", "prompt": "2D funny cartoon caricature club president smiling slyly, comic style"},
            {"locuteur": "P3", "texte": "Finalement, le salaire minimum me convient très bien, où est-ce qu'on signe ?", "prompt": "2D funny cartoon caricature football player panicking sweating profusely, comic art"},
        ]
    },
    {
        "id": "quotidien_wifi_famille",
        "titre": "Quand le Wi-Fi coupe pendant 3 secondes à la maison 😱📶",
        "hashtags": "#VieQuotidienne #Humour #CartoonFootAndBean #Drole #Sketch",
        "scenes": [
            {"locuteur": "P3", "texte": "Au secours ! La page ne charge plus ! Est-ce que c'est la fin du monde ou juste la box qui a planté ?", "prompt": "2D funny cartoon caricature young man screaming holding smartphone in living room, comic style"},
            {"locuteur": "P2", "texte": "Calme-toi, j'ai juste débranché la prise deux secondes pour passer l'aspirateur derrière le meuble !", "prompt": "2D funny cartoon caricature woman holding vacuum cleaner looking annoyed, comic style"},
            {"locuteur": "P1", "texte": "Mais tu es folle ! J'étais en pleine réunion importante en visioconférence avec mon patron !", "prompt": "2D funny cartoon caricature dad in suit pajama bottoms panicking at laptop, comic art"},
            {"locuteur": "P3", "texte": "Et moi j'allais gagner ma partie classée ! Maintenant mon personnage court contre un mur !", "prompt": "2D funny cartoon caricature gamer crying dramatically on floor, comic style"},
            {"locuteur": "P2", "texte": "Puisque tout le monde est déconnecté, profitez-en pour venir m'aider à mettre la table !", "prompt": "2D funny cartoon caricature woman smiling triumphantly holding plates, comic style"},
            {"locuteur": "P1", "texte": "Allô ? Patron ? Oui je vous entends parfaitement maintenant, la connexion est revenue !", "prompt": "2D funny cartoon caricature dad pretending to be on phone call running away, comic art"},
        ]
    },
    {
        "id": "quotidien_voisin_bricolage",
        "titre": "Le voisin du dessus le dimanche à 7h du matin 🔨😴",
        "hashtags": "#Voisins #HumourQuotidien #CartoonFootAndBean #Comedie #Reels",
        "scenes": [
            {"locuteur": "P1", "texte": "Il est sept heures du matin un dimanche ! Qui perce un trou dans le plafond à cette heure-là ?", "prompt": "2D funny cartoon caricature tired man in bed with messy hair covering ears, comic style"},
            {"locuteur": "P2", "texte": "On dirait qu'il essaie de creuser un tunnel jusqu'au centre de la Terre avec sa perceuse !", "prompt": "2D funny cartoon caricature sleepy woman in pajamas drinking coffee angrily, comic style"},
            {"locuteur": "P3", "texte": "Bonjour les voisins ! Je fixe juste une petite étagère pour ranger ma collection de cailloux !", "prompt": "2D funny cartoon caricature cheerful neighbor holding giant drill wearing helmet, comic style"},
            {"locuteur": "P1", "texte": "Une petite étagère ? Ça fait trois heures que tout notre lustre tremble comme un tremblement de terre !", "prompt": "2D funny cartoon caricature angry man shouting in hallway, big head, comic art"},
            {"locuteur": "P3", "texte": "Ne vous inquiétez pas, j'ai presque fini ! Il ne me reste plus que douze chevilles à poser.", "prompt": "2D funny cartoon caricature neighbor smiling innocently with toolbox, comic style"},
            {"locuteur": "P2", "texte": "Parfait, nous on va jouer de la trompette juste sous ta fenêtre dès que tu iras faire la sieste !", "prompt": "2D funny cartoon caricature woman holding shiny trumpet smiling wickedly, comic style"},
        ]
    }
]
def charger_memoire():
    if os.path.exists(FICHIER_MEMOIRE):
        try:
            with open(FICHIER_MEMOIRE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []


def sauvegarder_memoire(liste_ids):
    with open(FICHIER_MEMOIRE, "w", encoding="utf-8") as f:
        json.dump(liste_ids, f, indent=2, ensure_ascii=False)


def choisir_sketch():
    deja_vus = charger_memoire()
    disponibles = [s for s in SKETCHS if s["id"] not in deja_vus]
    if not disponibles:
        deja_vus = []
        disponibles = SKETCHS
    choix = random.choice(disponibles)
    return choix, deja_vus


async def generer_audio(texte, voix_cfg, fichier_sortie):
    communicate = edge_tts.Communicate(
        texte,
        voix_cfg["voix"],
        rate=voix_cfg["rate"],
        pitch=voix_cfg["pitch"]
    )
    await communicate.save(fichier_sortie)


def obtenir_duree_audio(fichier_audio):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", fichier_audio
    ]
    res = subprocess.run(cmd, capture_output=True, text=True, check=True)
    return float(res.stdout.strip())


def telecharger_image(prompt, index, fichier_sortie):
    prompt_encode = urllib.parse.quote(prompt)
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
    frames = int((duree + 0.35) * 25)
    if index % 2 == 0:
        zoom_expr = "min(zoom+0.0018,1.15)"
    else:
        zoom_expr = "if(lte(zoom,1.0),1.15,max(1.001,zoom-0.0018))"

    filtre = (
        f"scale=2160:3840,"
        f"zoompan=z='{zoom_expr}':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s=1080x1920:fps=25"
    )
    cmd = [
        "ffmpeg", "-y",
        "-loop", "1", "-i", image_path,
        "-i", audio_path,
        "-vf", filtre,
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "veryfast",
        "-c:a", "aac", "-b:a", "128k",
        "-shortest", clip_sortie
    ]
    subprocess.run(cmd, check=True)


def assembler_video(clips, video_finale):
    with open("liste_clips.txt", "w", encoding="utf-8") as f:
        for c in clips:
            f.write(f"file '{c}'\n")

    cmd = [
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", "liste_clips.txt",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast",
        "-c:a", "aac", "-b:a", "128k",
        video_finale
    ]
    subprocess.run(cmd, check=True)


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
    sketch, deja_vus = choisir_sketch()
    print(f"Creation du sketch : {sketch['id']}")
    clips = []

    for i, scene in enumerate(sketch["scenes"]):
        voix_cfg = VOIX[scene["locuteur"]]
        audio_file = f"audio_{i}.mp3"
        raw_img = f"raw_{i}.jpg"
        sub_img = f"sub_{i}.jpg"
        clip_file = f"clip_{i}.mp4"

        await generer_audio(scene["texte"], voix_cfg, audio_file)
        duree = obtenir_duree_audio(audio_file)
        telecharger_image(scene["prompt"], i, raw_img)
        incruster_sous_titres(raw_img, sub_img, scene["texte"], voix_cfg["couleur"])
        monter_scene(sub_img, audio_file, duree, i, clip_file)
        clips.append(clip_file)

    video_finale = "sketch_final.mp4"
    assembler_video(clips, video_finale)

    description = f"{sketch['titre']}\n\n{sketch['hashtags']}"
    publier_facebook(video_finale, sketch["titre"], description)

    deja_vus.append(sketch["id"])
    sauvegarder_memoire(deja_vus)
    print("Publication terminee avec succes !")


if __name__ == "__main__":
    asyncio.run(main())
  
