import streamlit as st
import soundfile as sf
from kokoro import KPipeline
from openai import OpenAI
from gradio_client import Client, handle_file
from moviepy.editor import VideoFileClip, ImageClip, AudioFileClip, concatenate_videoclips
import requests
import urllib.parse
import json
import os

st.set_page_config(page_title="Fictional Lore Roast Bot", page_icon="🔥")
st.title("🔥 Fictional Lore Roast Bot")

# Automatically load Groq API Key from Streamlit Secrets (with sidebar fallback)
if "GROQ_API_KEY" in st.secrets:
    api_key = st.secrets["GROQ_API_KEY"]
    st.sidebar.success("✅ Groq API Key loaded from Secrets!")
else:
    api_key = st.sidebar.text_input("Enter Groq API Key (gsk_...)", type="password")

hf_token = st.sidebar.text_input("Hugging Face Token (Optional, speeds up video)", type="password")

# Character Name Inputs
col1, col2 = st.columns(2)
with col1:
    char1_name = st.text_input("Character 1 Name", placeholder="e.g., Sasuke Uchiha")
with col2:
    char2_name = st.text_input("Character 2 Name", placeholder="e.g., Vegeta")

# Optional manual image override
with st.expander("Optional: Upload Custom Character Images (leave blank to auto-generate from name)"):
    u_col1, u_col2 = st.columns(2)
    with u_col1:
        custom_img1 = st.file_uploader("Custom Char 1 Image", type=["png", "jpg", "jpeg"])
    with u_col2:
        custom_img2 = st.file_uploader("Custom Char 2 Image", type=["png", "jpg", "jpeg"])

script_file = st.file_uploader("Upload Base Roast Script or Notes (.txt)", type=["txt"])

def get_character_portrait(name, save_path):
    """Fetches a front-facing portrait of the fictional character ready for lip-sync."""
    prompt = urllib.parse.quote(
        f"Front facing close up portrait of {name}, looking straight at camera, neutral expression, high quality anime or digital art, clean background"
    )
    url = f"https://pollinations.ai{prompt}?width=512&height=512&nologo=true"
    response = requests.get(url, timeout=30)
    with open(save_path, "wb") as handler:
        handler.write(response.content)

def animate_character(image_path, audio_path):
    """Animates the character's mouth to match the generated voice, with a fallback if HF is busy."""
    try:
        client = Client("vinthony/SadTalker", hf_token=hf_token if hf_token else None)
        result = client.predict(
            source_image=handle_file(image_path),
            driven_audio=handle_file(audio_path),
            preprocess="crop",
            still_mode=True,
            use_enhancer=False,
            batch_size=1,
            size=256,
            pose_style=0,
            api_name="/test"
        )
        return VideoFileClip(result)
    except Exception:
        audio_clip = AudioFileClip(audio_path)
        return (ImageClip(image_path)
                .set_duration(audio_clip.duration)
                .resize(lambda t: 1 + 0.04 * t)
                .set_audio(audio_clip))

if st.button("Generate Lore Roast Video") and script_file and char1_name and char2_name and api_key:
    raw_script = script_file.read().decode("utf-8")
    
    # Connect to Groq's OpenAI-compatible endpoint
    ai_client = OpenAI(
        base_url="https://groq.com",
        api_key=api_key
    )
    pipeline = KPipeline(lang_code='a')

    # Automatically scan 'assets' folder for all audio tracks
    valid_ext = (".mp3", ".wav", ".m4a")
    sfx_files = [f for f in os.listdir("assets") if f.lower().endswith(valid_ext)] if os.path.exists("assets") else []
    sfx_choices = sfx_files + ["none"]

    with st.spinner(f"1/4 Getting portraits for {char1_name} & {char2_name}..."):
        if custom_img1:
            with open("char1.jpg", "wb") as f:
                f.write(custom_img1.getbuffer())
        else:
            get_character_portrait(char1_name, "char1.jpg")

        if custom_img2:
            with open("char2.jpg", "wb") as f:
                f.write(custom_img2.getbuffer())
        else:
            get_character_portrait(char2_name, "char2.jpg")

    prompt = f"""
    You are a ruthless battle-rap roast writer. Take the uploaded script/notes between {char1_name} and {char2_name} and upgrade every line so they roast each other where the plot hurts most.
    
    Rules:
    - NO generic insults (no height, hairline, or mom jokes).
    - Attack their actual canon L's, failed arcs, dead mentors, terrible decisions, fraud moments, and plot armor.
    - Keep the dialogue punchy, disrespectful, and conversational.
    - Break the upgraded roast into a JSON list of lines assigned to 'Char1' ({char1_name}) or 'Char2' ({char2_name}).
    - After devastating lore punchlines, pick the best matching sound effect filename for the 'sfx' field from this exact list: {sfx_choices}. Use 'none' for setup lines.
    - Return ONLY valid JSON like: [{{"speaker": "Char1", "text": "...", "sfx": "{sfx_files[0] if sfx_files else 'none'}"}}]
    
    Base Script / Notes:
    {raw_script}
    """

    with st.spinner("2/4 Groq is cooking savage plot-accurate roasts & picking your SFX..."):
        response = ai_client.chat.completions.create(
            model="llama-3.3-70b-versatile",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.8
        )
        clean_json = response.choices[0].message.content.replace("```json", "").replace("```", "").strip()
        lines = json.loads(clean_json)

    video_clips = []

    with st.spinner("3/4 Generating voices, animating faces & cutting to WTF Judge..."):
        for i, item in enumerate(lines):
            is_char1 = item['speaker'] == 'Char1'
            voice = 'am_michael' if is_char1 else 'am_fenrir'
            img_path = "char1.jpg" if is_char1 else "char2.jpg"
            wav_path = f"line_{i}.wav"

            # Generate Voice
            generator = pipeline(item['text'], voice=voice, speed=1.1)
            for _, _, audio in generator:
                sf.write(wav_path, audio, 24000)

            # Animate Character Mouth
            char_clip = animate_character(img_path, wav_path)
            video_clips.append(char_clip)

            # Cut to "WTF Guy" Judge on Sound Effects
            sfx_name = item.get('sfx', 'none')
            sfx_path = os.path.join("assets", sfx_name)
            if sfx_name != 'none' and os.path.exists(sfx_path) and os.path.exists("assets/judge.jpg"):
                sfx_audio = AudioFileClip(sfx_path)
                judge_clip = (ImageClip("assets/judge.jpg")
                              .set_duration(sfx_audio.duration)
                              .resize(lambda t: 1 + 0.08 * t)
                              .set_audio(sfx_audio))
                video_clips.append(judge_clip)

    with st.spinner("4/4 Stitching final roast video..."):
        final_video = concatenate_videoclips(video_clips, method="compose")
        final_video.write_videofile("final_roast.mp4", fps=24, codec="libx264", audio_codec="aac")

    st.success("Roast Video Complete!")
    st.video("final_roast.mp4")
    with open("final_roast.mp4", "rb") as file:
        st.download_button("Download Roast Video (.mp4)", data=file, file_name="lore_roast.mp4", mime="video/mp4")
