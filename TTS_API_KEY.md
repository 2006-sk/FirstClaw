# Get an API key for human-like text-to-speech (ElevenLabs)

This app uses **ElevenLabs** for high-quality, human-like TTS when you set an API key.

## Steps

1. **Sign up**  
   Go to **[elevenlabs.io](https://elevenlabs.io)** and create an account.

2. **Get your API key**  
   - Click your **profile picture (avatar)** (top right).  
   - Open **Profile + API key** or **API key**.  
   - Click **Create API key** or copy your existing key.  
   - It looks like: `sk_...` or a long string.

3. **Get a Voice ID** (which voice to use)  
   - In the dashboard, go to **Voice Library** (or **Voices**).  
   - Pick a voice you like (e.g. **Rachel**, **Adam**).  
   - Open the voice → copy its **Voice ID** (e.g. `21m00Tcm4TlvDq8ikWAM` for Rachel).  
   - **Free tier:** You can’t use most pre-made library voices via the API. Use **your own cloned voice**: create one in **Voice Lab** → **Add Voice** → **Instant** or **Professional** clone, then use that voice’s Voice ID.

4. **Add to your project**  
   In the project root, copy the example env file and edit `.env`:

   ```bash
   cp .env.example .env
   ```

   Then set in `.env`:

   ```
   ELEVENLABS_API_KEY=your_key_here
   ELEVENLABS_VOICE_ID=your_voice_id_here
   ```

   Default voice ID `21m00Tcm4TlvDq8ikWAM` is Rachel (works on **paid** plans; free tier use your cloned voice ID).

5. **Restart the server**  
   Stop the app (Ctrl+C) and start it again so it loads the new `.env`. Use the venv:

   ```bash
   ./run.sh
   ```

   Then test at **http://localhost:8000/test** — you should hear the ElevenLabs voice.

## Summary

| What        | Where |
|------------|--------|
| Sign up     | [elevenlabs.io](https://elevenlabs.io) |
| API key     | Profile (avatar) → **API key** |
| Voice ID    | **Voice Library** or **Voice Lab** (cloned voice) → copy Voice ID |

If `ELEVENLABS_API_KEY` is not set, the app falls back to **Edge TTS** (free, no key, less human-like).
