import os
import json
import time
import base64
import random
import asyncio
import subprocess
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
import requests
import edge_tts
import imageio_ffmpeg
from PIL import Image, ImageEnhance
from io import BytesIO

# Configuration FFmpeg
FFMPEG_BIN = imageio_ffmpeg.get_ffmpeg_exe()
os.makedirs("/tmp/bin", exist_ok=True)
if not os.path.exists("/tmp/bin/ffmpeg"):
    os.symlink(FFMPEG_BIN, "/tmp/bin/ffmpeg")
os.environ["PATH"] = "/tmp/bin:" + os.environ["PATH"]

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "").strip()
FB_PAGE_ID = os.environ.get("FB_COMEDIE_PAGE_ID", "").strip()
FB_PAGE_TOKEN = os.environ.get("FB_COMEDIE_PAGE_TOKEN", "").strip()

WORK_DIR = "/tmp/cartoon_gemini_hd"
os.makedirs(WORK_DIR, exist_ok=True)

# 4 voix françaises distinctes
VOIX_ROLES = {
    "narrateur": "fr-FR-RemyMultilingualNeural",
    "homme1": "fr-FR-HenriNeural",
    "femme": "fr-FR-DeniseNeural",
    "homme2": "fr-CA-AntoineNeural"
}

THEMES_HISTOIRES = [
    "Une journée catastrophique au supermarché avec 4 clients et un caissier",
    "Un pique-nique à la campagne qui tourne au désastre avec la météo et des animaux",
    "Un match de football amateur dans un stade de quartier avec un arbitre sévère et des supporters",
    "La réparation d'une voiture en panne devant une maison de banlieue avec des voisins curieux",
    "Une visite mouvementée chez le dentiste et dans la salle d'attente pleine de monde",
    "Un voyage en bus bondé à travers la ville avec un chauffeur impatient et des passagers",
    "Un concours de cuisine en plein air dans un parc verdoyant avec un jury exigeant",
    "Un entraînement de football sous le soleil avec un coach exigeant et des joueurs maladroits"
]

def charger_historique():
    if os.path.exists("videos_vues.json"):
        try:
            with open("videos_vues.json", "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def sauvegarder_historique(historique):
    with open("videos_vues.json", "w", encoding="utf-8") as f:
        json.dump(historique[-100:], f, ensure_ascii=False, indent=2)

def generer_scenario_gemini(historique):
    theme = random.choice(THEMES_HISTOIRES)
    prompt = f"""
Tu es un scénariste de dessins animés humoristiques façon "Mr Bean : The Animated Series".
Crée une histoire drôle et vivante en français sur le thème : "{theme}".
Titres déjà utilisés à éviter : {historique[-10:]}.

Contraintes strictes :
1. L'histoire doit contenir exactement 20 scènes courtes (pour une vidéo totale de 1 minute 20 à 2 minutes).
2. Il doit y avoir 3 ou 4 personnages différents qui interviennent (rôles possibles : "narrateur", "homme1", "femme", "homme2").
3. Chaque scène doit avoir :
   - "role": parmi ["narrateur", "homme1", "femme", "homme2"]
   - "texte": 1 à 2 phrases naturelles et expressives en français (environ 12 à 18 mots par scène, sans aucun emoji).
   - "image_prompt": description visuelle détaillée en ANGLAIS pour illustrer EXACTEMENT ce que dit le texte.
     STYLE OBLIGATOIRE : "2D cartoon illustration in the style of Mr Bean The Animated Series, bold black outlines, expressive funny characters".
     DÉCOR OBLIGATOIRE : Décrire un décor complet et riche (houses, street, green grass, blue sky with clouds, trees, detailed room interior, stadium, shops, etc.). JAMAIS de fond uni bleu ou jaune.
   - "sfx": un effet sonore parmi ["aucun", "sifflet", "choc", "klaxon", "alerte", "magie", "pas", "applaudissements"].

Réponds UNIQUEMENT au format JSON valide :
{{
  "titre": "Titre accrocheur en français",
  "description": "Courte description Facebook amusante",
  "scenes": [
    {{
      "role": "narrateur",
      "texte": "...",
      "image_prompt": "...",
      "sfx": "aucun"
    }}
  ]
}}
"""
    if GEMINI_API_KEY:
        domaine_google = "".join(["generativelanguage", ".", "googleapis", ".", "com"])
        url = f"https://{domaine_google}/v1beta/models/gemini-2.5-flash:generateContent?key={GEMINI_API_KEY}"
        payload = {
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "responseMimeType": "application/json",
                "temperature": 0.85
            }
        }
        resp = requests.post(url, json=payload, timeout=45)
        if resp.status_code == 200:
            data = resp.json()
            texte_json = data["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(texte_json)
        else:
            print(f"[AVERTISSEMENT Gemini Texte] {resp.status_code} : {resp.text}")

    domaine_poll_txt = "".join(["text", ".", "pollinations", ".", "ai"])
    url_fallback = f"https://{domaine_poll_txt}/openai"
    resp = requests.post(url_fallback, json={
        "messages": [{"role": "user", "content": prompt}],
        "jsonMode": True
    }, timeout=60)
    contenu = resp.json()["choices"][0]["message"]["content"]
    contenu = contenu.replace("```json", "").replace("```", "").strip()
    return json.loads(contenu)
def generer_image_gemini_hd(index, prompt_scene):
    chemin_img = os.path.join(WORK_DIR, f"scene_{index:02d}.jpg")
    prompt_complet = (
        f"{prompt_scene}. Style: 2D cartoon animation like Mr Bean The Animated Series, "
        "bold clean black outlines, rich detailed background with houses, nature, trees, sky, "
        "grass, street, or detailed indoor environment, NO plain solid color background, "
        "vibrant colors, sharp high definition, vertical 9:16 framing, no text, no watermark."
    )

    if GEMINI_API_KEY:
        domaine_google = "".join(["generativelanguage", ".", "googleapis", ".", "com"])
        for essai in range(2):
            try:
                url_gemini_img = f"https://{domaine_google}/v1beta/models/gemini-2.5-flash-image:generateContent?key={GEMINI_API_KEY}"
                payload = {
                    "contents": [{"parts": [{"text": prompt_complet}]}],
                    "generationConfig": {
                        "responseModalities": ["IMAGE"],
                        "imageConfig": {"aspectRatio": "9:16"}
                    }
                }
                resp = requests.post(url_gemini_img, json=payload, timeout=45)
                if resp.status_code == 200:
                    parts = resp.json()["candidates"][0]["content"]["parts"]
                    for part in parts:
                        if "inlineData" in part:
                            img_bytes = base64.b64decode(part["inlineData"]["data"])
                            img = Image.open(BytesIO(img_bytes)).convert("RGB")
                            img = img.resize((1080, 1920), Image.Resampling.LANCZOS)
                            img = ImageEnhance.Sharpness(img).enhance(1.25)
                            img.save(chemin_img, "JPEG", quality=95)
                            print(f"[OK] Image HD {index+1} générée via Gemini 2.5 Flash Image")
                            return chemin_img
                elif resp.status_code == 429:
                    print(f"Quota minute atteint sur scène {index+1}, pause de 15s...")
                    time.sleep(15)
                else:
                    print(f"Gemini Flash Image code {resp.status_code} scène {index+1}")
                    break
            except Exception as e:
                print(f"Erreur Gemini Flash Image scène {index+1} : {e}")
                break

        try:
            url_imagen = f"https://{domaine_google}/v1beta/models/imagen-3.0-generate-002:predict?key={GEMINI_API_KEY}"
            payload = {
                "instances": [{"prompt": prompt_complet}],
                "parameters": {"sampleCount": 1, "aspectRatio": "9:16"}
            }
            resp = requests.post(url_imagen, json=payload, timeout=45)
            if resp.status_code == 200:
                b64 = resp.json()["predictions"][0]["bytesBase64Encoded"]
                img = Image.open(BytesIO(base64.b64decode(b64))).convert("RGB")
                img = img.resize((1080, 1920), Image.Resampling.LANCZOS)
                img = ImageEnhance.Sharpness(img).enhance(1.25)
                img.save(chemin_img, "JPEG", quality=95)
                print(f"[OK] Image HD {index+1} générée via Imagen 3")
                return chemin_img
        except Exception as e:
            print(f"Imagen 3 scène {index+1} erreur : {e}")

    encoded = urllib.parse.quote(prompt_complet)
    seed = random.randint(1, 999999)
    domaine_poll_img = "".join(["image", ".", "pollinations", ".", "ai"])
    url_fb = f"https://{domaine_poll_img}/prompt/{encoded}?width=576&height=1024&seed={seed}"
    resp = requests.get(url_fb, timeout=60)
    img = Image.open(BytesIO(resp.content)).convert("RGB")
    w, h = img.size
    img = img.crop((0, 0, w, int(h * 0.92)))
    img = img.resize((1080, 1920), Image.Resampling.LANCZOS)
    img = ImageEnhance.Sharpness(img).enhance(1.3)
    img.save(chemin_img, "JPEG", quality=95)
    print(f"[OK] Image {index+1} générée via secours Pollinations")
    return chemin_img

async def generer_tous_audios(scenes):
    taches = []
    chemins = []
    for i, sc in enumerate(scenes):
        role = sc.get("role", "narrateur").lower()
        voix = VOIX_ROLES.get(role, VOIX_ROLES["narrateur"])
        texte = sc.get("texte", "Quelle journée incroyable !")
        chemin_mp3 = os.path.join(WORK_DIR, f"voix_{i:02d}.mp3")
        chemins.append(chemin_mp3)
        communicate = edge_tts.Communicate(texte, voix, rate="+4%")
        taches.append(communicate.save(chemin_mp3))
    await asyncio.gather(*taches)
    return chemins

def creer_sfx_wav(sfx_type, chemin_wav):
    filtres = {
        "sifflet": "aevalsrc='0.4*sin(2*PI*2800*t)*sin(2*PI*35*t)':d=0.6",
        "choc": "anoisesrc=d=0.4:c=pink:a=0.7,afade=t=out:st=0.05:d=0.35",
        "klaxon": "aevalsrc='0.35*sin(2*PI*420*t)+0.35*sin(2*PI*520*t)':d=0.7",
        "alerte": "aevalsrc='0.3*sin(2*PI*(800+400*sin(2*PI*6*t))*t)':d=0.8",
        "magie": "aevalsrc='0.25*sin(2*PI*(600+900*t)*t)':d=0.9,afade=t=out:st=0.5:d=0.4",
        "pas": "anoisesrc=d=0.8:c=brown:a=0.5,atempo=2.0",
        "applaudissements": "anoisesrc=d=1.2:c=white:a=0.35,bandpass=f=1200:width_type=h:w=800,afade=t=out:st=0.7:d=0.5"
    }
    expr = filtres.get(sfx_type)
    if not expr:
        return None
    cmd = [
        "ffmpeg", "-y", "-f", "lavfi", "-i", expr,
        "-ar", "44100", "-ac", "2", chemin_wav
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return chemin_wav if os.path.exists(chemin_wav) else None
def obtenir_duree_audio(chemin_audio):
    cmd = ["ffmpeg", "-i", chemin_audio]
    res = subprocess.run(cmd, stderr=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    for ligne in res.stderr.splitlines():
        if "Duration:" in ligne:
            temps_str = ligne.split("Duration:")[1].split(",")[0].strip()
            h, m, s = temps_str.split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    return 4.5

def monter_scene_rapide(index, chemin_img, chemin_voix, sfx_type):
    duree = obtenir_duree_audio(chemin_voix) + 0.35
    chemin_audio_mix = os.path.join(WORK_DIR, f"mix_{index:02d}.wav")
    chemin_sfx = os.path.join(WORK_DIR, f"sfx_{index:02d}.wav")
    sfx_genere = creer_sfx_wav(sfx_type, chemin_sfx)

    if sfx_genere:
        cmd_audio = [
            "ffmpeg", "-y", "-i", chemin_voix, "-i", sfx_genere,
            "-filter_complex",
            f"[0:a]aresample=44100,aformat=channel_layouts=stereo,apad=whole_dur={duree}[v];"
            f"[1:a]volume=0.55[s];[v][s]amix=inputs=2:duration=first[out]",
            "-map", "[out]", "-ar", "44100", "-ac", "2", chemin_audio_mix
        ]
    else:
        cmd_audio = [
            "ffmpeg", "-y", "-i", chemin_voix,
            "-af", f"aresample=44100,aformat=channel_layouts=stereo,apad=whole_dur={duree}",
            "-ar", "44100", "-ac", "2", chemin_audio_mix
        ]
    subprocess.run(cmd_audio, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    chemin_clip = os.path.join(WORK_DIR, f"clip_{index:02d}.mp4")
    fps = 25
    nb_frames = int(duree * fps)
    mouvements = [
        f"scale=1200:2134,zoompan=z='min(zoom+0.0012,1.12)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={nb_frames}:s=1080x1920:fps={fps}",
        f"scale=1200:2134,zoompan=z='1.12-0.0012*on':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={nb_frames}:s=1080x1920:fps={fps}",
        f"scale=1200:2134,zoompan=z='1.08':x='min(iw-iw/zoom,on*1.5)':y='ih/2-(ih/zoom/2)':d={nb_frames}:s=1080x1920:fps={fps}"
    ]
    filtre_video = mouvements[index % len(mouvements)] + ",unsharp=5:5:0.8:5:5:0.0,format=yuv420p"

    cmd_video = [
        "ffmpeg", "-y",
        "-loop", "1", "-framerate", str(fps), "-i", chemin_img,
        "-i", chemin_audio_mix,
        "-vf", filtre_video,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "20",
        "-c:a", "aac", "-b:a", "128k",
        "-t", str(duree),
        chemin_clip
    ]
    subprocess.run(cmd_video, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return chemin_clip

def assembler_video_finale(liste_clips, chemin_final):
    fichier_liste = os.path.join(WORK_DIR, "concat.txt")
    with open(fichier_liste, "w", encoding="utf-8") as f:
        for clip in liste_clips:
            f.write(f"file '{clip}'\n")

    chemin_brut = os.path.join(WORK_DIR, "brut.mp4")
    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", fichier_liste,
        "-c", "copy", chemin_brut
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    duree_totale = obtenir_duree_audio(chemin_brut)
    cmd_final = [
        "ffmpeg", "-y",
        "-i", chemin_brut,
        "-f", "lavfi", "-i", f"aevalsrc='0.03*sin(2*PI*261.63*t)*sin(2*PI*2*t)+0.02*sin(2*PI*329.63*t)':d={duree_totale}",
        "-filter_complex", "[0:a][1:a]amix=inputs=2:duration=first[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "160k",
        "-movflags", "+faststart",
        chemin_final
    ]
    subprocess.run(cmd_final, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print(f"[OK] Vidéo finale assemblée ({duree_totale:.1f}s) : {chemin_final}")

def publier_facebook(chemin_video, titre, description):
    if not FB_PAGE_ID or not FB_PAGE_TOKEN:
        print("Identifiants Facebook manquants.")
        return False

    domaine_fb = "".join(["graph-video", ".", "facebook", ".", "com"])
    url = f"https://{domaine_fb}/v20.0/{FB_PAGE_ID}/videos"
    with open(chemin_video, "rb") as video_file:
        files = {"source": ("cartoon_gemini_hd.mp4", video_file, "video/mp4")}
        data = {
            "access_token": FB_PAGE_TOKEN,
            "title": titre,
            "description": f"{titre}\n\n{description}\n\n#Cartoon #Humour #Histoire #Animation"
        }
        resp = requests.post(url, data=data, files=files, timeout=180)
        if resp.status_code == 200:
            print(f"[SUCCÈS] Vidéo publiée sur Facebook ! ID : {resp.json().get('id')}")
            return True
        else:
            print(f"[ERREUR FB] {resp.status_code} : {resp.text}")
            return False

def main():
    debut = time.time()
    historique = charger_historique()
    print("1. Génération du scénario multi-personnages via Gemini...")
    scenario = generer_scenario_gemini(historique)
    titre = scenario.get("titre", "Les aventures folles du quotidien")
    description = scenario.get("description", "Une nouvelle histoire animée pleine de rebondissements !")
    scenes = scenario.get("scenes", [])[:22]
    print(f"Scénario prêt : '{titre}' ({len(scenes)} scènes)")

    print("2. Génération des 4 voix distinctes en parallèle...")
    chemins_voix = asyncio.run(generer_tous_audios(scenes))

    print("3. Génération séquentielle des illustrations HD via Gemini...")
    chemins_images = []
    for i, sc in enumerate(scenes):
        img_path = generer_image_gemini_hd(i, sc.get("image_prompt", "funny cartoon street scene"))
        chemins_images.append(img_path)
        if i < len(scenes) - 1:
            time.sleep(6.5)

    print("4. Montage rapide des scènes avec effets sonores...")
    clips = [None] * len(scenes)
    with ThreadPoolExecutor(max_workers=4) as executor:
        futures_clips = {
            executor.submit(
                monter_scene_rapide,
                i,
                chemins_images[i],
                chemins_voix[i],
                scenes[i].get("sfx", "aucun")
            ): i
            for i in range(len(scenes))
        }
        for future in futures_clips:
            idx = futures_clips[future]
            clips[idx] = future.result()

    chemin_final = os.path.join(WORK_DIR, "video_finale_hd.mp4")
    assembler_video_finale(clips, chemin_final)

    print("5. Publication sur la Page Facebook...")
    if publier_facebook(chemin_final, titre, description):
        historique.append(titre)
        sauvegarder_historique(historique)

    print(f"Terminé en {time.time() - debut:.1f} secondes !")

if __name__ == "__main__":
    main()
