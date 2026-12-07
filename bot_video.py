import os
import json
import time
import random
import asyncio
import subprocess
import urllib.parse
import requests
import edge_tts
import imageio_ffmpeg
from huggingface_hub import InferenceClient

FFMPEG_BIN = imageio_ffmpeg.get_ffmpeg_exe()
FB_PAGE_ID = os.environ.get("FB_COMEDIE_PAGE_ID", "").strip()
FB_PAGE_TOKEN = os.environ.get("FB_COMEDIE_PAGE_TOKEN", "").strip()
HF_TOKEN = os.environ.get("HF_TOKEN", "").strip()

MEMOIRE_FILE = "videos_vues.json"
STARS_FILE = "foot_stars.json"
WORK_DIR = "tmp_video"
os.makedirs(WORK_DIR, exist_ok=True)

VOIX_FR = {
    "narrateur": "fr-FR-HenriNeural",
    "perso1": "fr-FR-DeniseNeural",
    "perso2": "fr-FR-RemyMultilingualNeural",
}

MODELES_VIDEO_HF = [
    "Wan-AI/Wan2.1-T2V-14B",
    "Lightricks/LTX-Video",
    "tencent/HunyuanVideo",
]


def charger_json(chemin, defaut):
    if os.path.exists(chemin):
        try:
            with open(chemin, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return defaut
    return defaut


def sauver_json(chemin, data):
    with open(chemin, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def generer_scenario(titres_vus, stars_data):
    mode_foot = random.choice([True, True, False])
    sujet_extra = ""
    if mode_foot and isinstance(stars_data, dict) and stars_data:
        clubs = list(stars_data.keys())
        club = random.choice(clubs)
        infos = stars_data[club]
        sujet_extra = f"Thème imposé : parodie cartoon du club {club} ({json.dumps(infos, ensure_ascii=False)[:350]})."
    else:
        sujet_extra = "Thème imposé : sketch comique muet et absurde du quotidien façon Mr Bean."

    prompt_sys = (
        "Tu es un scénariste de dessins animés comiques 3D burlesques (style Mr Bean & caricature football). "
        "Réponds UNIQUEMENT en JSON valide sans balises markdown. "
        "Format exact : "
        '{"titre": "Titre court drôle en français", '
        '"description_fb": "Texte court avec emojis et hashtags #CartoonFoot #Comedie #Humour", '
        '"scenes": ['
        '{"prompt_video": "3D cartoon caricature style, vertical 9:16, exaggerated funny facial expressions, vibrant colors, no text, no subtitles, [ACTION IN ENGLISH]", '
        '"voix": "narrateur|perso1|perso2", '
        '"texte_fr": "Réplique drôle courte en français (12 à 20 mots)", '
        '"bruitage": "sifflet|choc|var|aucun"}'
        "]}. "
        "Génère exactement 6 scènes pour une vidéo totale de 50 à 70 secondes."
    )

    prompt_user = (
        f"{sujet_extra} "
        f"Évite absolument ces titres déjà utilisés : {titres_vus[-15:]}. "
        "Chaque prompt_video doit être en anglais, très visuel, dynamique, style animation 3D Pixar/cartoon, sans texte ni sous-titres."
    )

    try:
        resp = requests.post(
            "https://pollinations.ai",
            json={
                "messages": [
                    {"role": "system", "content": prompt_sys},
                    {"role": "user", "content": prompt_user},
                ],
                "jsonMode": True,
            },
            timeout=60,
        )
        if resp.status_code == 200:
            contenu = resp.json()["choices"][0]["message"]["content"]
            contenu = contenu.replace("```json", "").replace("```", "").strip()
            data = json.loads(contenu)
            if "scenes" in data and len(data["scenes"]) >= 4:
                return data
    except Exception as e:
        print(f"Fallback scénario suite erreur API texte : {e}")

    return {
        "titre": f"Carton Rouge pour le Coach #{random.randint(100, 999)}",
        "description_fb": "Quand l'arbitre sort la VAR pour un lacet défait ! 😂⚽ #CartoonFoot #Humour #Football",
        "scenes": [
            {
                "prompt_video": "3D cartoon caricature style, funny football striker with giant head tripping over his own shoelaces in a packed stadium, exaggerated shocked face, vibrant colors, no text",
                "voix": "narrateur",
                "texte_fr": "Quatre-vingt-neuvième minute, le buteur star s'élance seul face au but vide... mais oublie ses lacets !",
                "bruitage": "choc",
            },
            {
                "prompt_video": "3D cartoon caricature referee blowing a giant silver whistle with cheeks puffed out, dramatic comic zoom, vibrant stadium lighting, no text",
                "voix": "perso1",
                "texte_fr": "Coup de sifflet immédiat ! L'arbitre court vers l'écran de la VAR comme si sa vie en dépendait !",
                "bruitage": "sifflet",
            },
            {
                "prompt_video": "3D cartoon caricature football coach tearing his hair out in panic on the touchline, funny exaggerated eyes popping out, vibrant colors, no text",
                "voix": "perso2",
                "texte_fr": "Non mais c'est pas possible ! Même ma grand-mère marque ce but avec des pantoufles !",
                "bruitage": "var",
            },
            {
                "prompt_video": "3D cartoon caricature goalkeeper dancing a silly victory dance in front of the goal net, comical expression, bright stadium lights, no text",
                "voix": "narrateur",
                "texte_fr": "Pendant ce temps, le gardien adverse célèbre déjà l'arrêt du siècle sans avoir touché le ballon !",
                "bruitage": "aucun",
            },
            {
                "prompt_video": "3D cartoon caricature referee showing a huge glowing red card to a stray pigeon on the pitch, absurd comedy scene, vibrant colors, no text",
                "voix": "perso1",
                "texte_fr": "Décision finale de la VAR : carton rouge direct pour le pigeon qui a déconcentré l'attaquant !",
                "bruitage": "sifflet",
            },
                ],
    }


async def _synthetiser_voix(texte, voix_key, chemin_mp3):
    voix_id = VOIX_FR.get(voix_key, VOIX_FR["narrateur"])
    communicate = edge_tts.Communicate(texte, voix_id, rate="+5%")
    await communicate.save(chemin_mp3)



def obtenir_duree(fichier):
    cmd = [FFMPEG_BIN, "-i", fichier]
    res = subprocess.run(cmd, stderr=subprocess.PIPE, stdout=subprocess.PIPE, text=True)
    for ligne in res.stderr.splitlines():
        if "Duration:" in ligne:
            part = ligne.split("Duration:")[1].split(",")[0].strip()
            h, m, s = part.split(":")
            return float(h) * 3600 + float(m) * 60 + float(s)
    return 8.0


def generer_bruitage(type_bruit, chemin_wav):
    if type_bruit == "sifflet":
        filtre = "sine=frequency=3400:duration=0.45,tremolo=f=18:d=0.8,volume=0.35"
    elif type_bruit == "choc":
        filtre = "anoisesrc=color=brown:duration=0.35,afade=t=out:st=0.05:d=0.3,volume=0.6"
    elif type_bruit == "var":
        filtre = "sine=frequency=1200:duration=0.25,adelay=100|100,volume=0.35"
    else:
        return None

    cmd = [
        FFMPEG_BIN, "-y",
        "-f", "lavfi", "-i", filtre,
        "-ar", "44100", "-ac", "2",
        chemin_wav,
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return chemin_wav if os.path.exists(chemin_wav) else None


def generer_clip_video_hf(prompt, index):
    chemin_mp4 = os.path.join(WORK_DIR, f"raw_clip_{index}.mp4")
    client = InferenceClient(token=HF_TOKEN)

    for modele in MODELES_VIDEO_HF:
        try:
            print(f"Génération vidéo HF scène {index} avec {modele}...")
            video_bytes = client.text_to_video(
                prompt,
                model=modele,
            )
            with open(chemin_mp4, "wb") as f:
                f.write(video_bytes)
            if os.path.exists(chemin_mp4) and os.path.getsize(chemin_mp4) > 10000:
                print(f"Succès vidéo HF scène {index} ({modele})")
                return chemin_mp4
        except Exception as e:
            print(f"Échec modèle {modele} scène {index} : {e}")
            time.sleep(2)

    print(f"Passage en secours animé scène {index}...")
    chemin_img = os.path.join(WORK_DIR, f"fallback_{index}.jpg")
    base_url = "https://pollinations.ai"
    prompt_court = urllib.parse.quote(prompt[:180])
    url_img = f"{base_url}{prompt_court}?width=768&height=768&seed={random.randint(1,99999)}&safe=false"
    try:
        r = requests.get(url_img, timeout=60)
        if r.status_code == 200 and len(r.content) > 5000:
            with open(chemin_img, "wb") as f:
                f.write(r.content)
    except Exception as e:
        print(f"Secours image échoué scène {index} : {e}")

    if not os.path.exists(chemin_img):
        subprocess.run(
            [FFMPEG_BIN, "-y", "-f", "lavfi", "-i", "color=c=0x1a472a:s=1080x1920:d=5", "-r", "30", "-c:v", "libx264", "-pix_fmt", "yuv420p", chemin_mp4],
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
        )
        return chemin_mp4

    cmd = [
        FFMPEG_BIN, "-y",
        "-loop", "1", "-i", chemin_img,
        "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,zoompan=z='min(zoom+0.0015,1.15)':d=150:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920",
        "-t", "5", "-r", "30",
        "-c:v", "libx264", "-pix_fmt", "yuv420p",
        chemin_mp4,
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return chemin_mp4


def monter_scene(index, clip_brut, audio_voix, audio_bruit, duree_cible):
    chemin_scene = os.path.join(WORK_DIR, f"scene_finale_{index}.mp4")
    duree_finale = max(duree_cible + 0.6, 5.0)

    # Mixage voix + bruitage éventuel
    chemin_audio_mix = os.path.join(WORK_DIR, f"mix_{index}.wav")
    if audio_bruit and os.path.exists(audio_bruit):
        cmd_audio = [
            FFMPEG_BIN, "-y",
            "-i", audio_voix,
            "-i", audio_bruit,
            "-filter_complex", "[0:a]volume=1.15[v];[1:a]volume=0.85[b];[v][b]amix=inputs=2:duration=first[out]",
            "-map", "[out]",
            "-ar", "44100", "-ac", "2",
            chemin_audio_mix,
        ]
    else:
        cmd_audio = [
            FFMPEG_BIN, "-y",
            "-i", audio_voix,
            "-af", "volume=1.15",
            "-ar", "44100", "-ac", "2",
            chemin_audio_mix,
        ]
    subprocess.run(cmd_audio, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    # Boucle fluide du clip vidéo IA sur toute la durée de la réplique, format 1080x1920 sans aucun sous-titre
    cmd_video = [
        FFMPEG_BIN, "-y",
        "-stream_loop", "-1",
        "-i", clip_brut,
        "-i", chemin_audio_mix,
        "-t", f"{duree_finale:.2f}",
        "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,fps=30",
        "-c:v", "libx264", "-preset", "fast", "-crf", "22", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
        "-shortest",
        chemin_scene,
    ]
    subprocess.run(cmd_video, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return chemin_scene


def assembler_video_finale(liste_scenes, sortie_mp4):
    fichier_liste = os.path.join(WORK_DIR, "concat.txt")
    with open(fichier_liste, "w", encoding="utf-8") as f:
        for sc in liste_scenes:
            f.write(f"file '{os.path.abspath(sc)}'\n")

    # Fond musical léger + ambiance stade générés par FFmpeg
    ambiance_wav = os.path.join(WORK_DIR, "ambiance.wav")
    cmd_amb = [
        FFMPEG_BIN, "-y",
        "-f", "lavfi",
        "-i", "anoisesrc=color=pink:duration=120,lowpass=f=450,volume=0.04",
        "-ar", "44100", "-ac", "2",
        ambiance_wav,
    ]
    subprocess.run(cmd_amb, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    temp_concat = os.path.join(WORK_DIR, "temp_concat.mp4")
    subprocess.run(
        [FFMPEG_BIN, "-y", "-f", "concat", "-safe", "0", "-i", fichier_liste, "-c", "copy", temp_concat],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )

    cmd_final = [
        FFMPEG_BIN, "-y",
        "-i", temp_concat,
        "-i", ambiance_wav,
        "-filter_complex", "[0:a][1:a]amix=inputs=2:duration=first:dropout_transition=2[aout]",
        "-map", "0:v", "-map", "[aout]",
        "-c:v", "copy",
        "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2",
        "-movflags", "+faststart",
        sortie_mp4,
    ]
    subprocess.run(cmd_final, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return os.path.exists(sortie_mp4)


def publier_facebook(video_path, titre, description):
    if not FB_PAGE_ID or not FB_PAGE_TOKEN:
        print("Identifiants Facebook manquants.")
        return False

        url = "https://" + "https://facebook.com" + "/v19.0/" + FB_PAGE_ID + "/videos"
    with open(video_path, "rb") as vf:
        files = {"source": ("cartoon_foot_bean.mp4", vf, "video/mp4")}
        data = {
            "access_token": FB_PAGE_TOKEN,
            "title": titre,
            "description": description,
        }
        resp = requests.post(url, data=data, files=files, timeout=180)

    print("Réponse Facebook :", resp.status_code, resp.text)
    return resp.status_code == 200


def main():
    titres_vus = charger_json(MEMOIRE_FILE, [])
    stars_data = charger_json(STARS_FILE, {})

    scenario = generer_scenario(titres_vus, stars_data)
    titre = scenario.get("titre", "Cartoon Foot & Bean")
    description = scenario.get("description_fb", "#CartoonFoot #Humour")
    scenes = scenario.get("scenes", [])

    print(f"Scénario retenu : {titre} ({len(scenes)} scènes)")
    clips_montes = []

    for i, sc in enumerate(scenes):
        voix_mp3 = os.path.join(WORK_DIR, f"voix_{i}.mp3")
        asyncio.run(_synthetiser_voix(sc["texte_fr"], sc.get("voix", "narrateur"), voix_mp3))
        duree_voix = obtenir_duree(voix_mp3)

        bruit_wav = os.path.join(WORK_DIR, f"bruit_{i}.wav")
        bruit_ok = generer_bruitage(sc.get("bruitage", "aucun"), bruit_wav)

        clip_brut = generer_clip_video_hf(sc["prompt_video"], i)
        clip_monte = monter_scene(i, clip_brut, voix_mp3, bruit_ok, duree_voix)
        if os.path.exists(clip_monte):
            clips_montes.append(clip_monte)

    video_finale = os.path.join(WORK_DIR, "output_final.mp4")
    if clips_montes and assembler_video_finale(clips_montes, video_finale):
        print(f"Vidéo finale assemblée ({obtenir_duree(video_finale):.1f}s)")
        if publier_facebook(video_finale, titre, description):
            titres_vus.append(titre)
            sauver_json(MEMOIRE_FILE, titres_vus)
            print("Publication Facebook réussie et mémoire mise à jour !")
    else:
        print("Erreur lors de l'assemblage vidéo.")


if __name__ == "__main__":
    main()
    
