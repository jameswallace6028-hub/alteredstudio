# Altered Studio Director · Final prototype

Director is a local storyboard editor for short dialogue videos. It uses your existing Altered Studio model installation. The sample, **The Spare Key**, has six original 9:16 reference images, recurring characters and a 23-second script.

## Update your working Mac installation

1. Quit Altered Studio by closing its **launcher Terminal window**, then close the browser tab.
2. Unzip this package. Open **Apply_Altered_Studio_Update.command** from the extracted folder and choose the existing folder where you normally run Altered Studio. The script saves the old app files and copies your project records into an `update-backup.*` folder before updating. Your working runtime and media stay in place.
3. Open **Launch.command** from your existing folder. The new workspace opens at [127.0.0.1:8192/director](http://127.0.0.1:8192/director). **Classic editor** opens the older interface.
4. Optional. Run **Install_Voices.command** once from the updated folder and refresh Director. It downloads about 121 MB of model files plus dependencies. The six Kokoro voices generate locally once installed. macOS system voices and uploads also work without Kokoro.

If Finder will not open a script, open Terminal, type `bash ` including the trailing space, drag the script onto the Terminal window, and press Return. Review any permission prompt before allowing it.

If you are setting up from scratch, read **START_HERE.md**, run **Setup.command** and then **Install_Quality_Model.command** for the standard MLX model. On an install that already generates MLX video, skip those downloads.

## Make your first clip

1. Choose **Open sample** and select **Shot 1**. This is your first real local motion test. The preview initially shows its starting still.
2. Pick a voice, choose **Prepare voice**, and listen. Try **Heart** for Mira and **Michael** for Cal if you installed the AI voices. You can upload a recording of your own reading and use **Audio in/out** to isolate the line. Click **Approve voice** when the delivery is right.
3. Confirm **LTX 2.3 MLX**, **Balanced**, **4 seconds**, and **Drive mouth motion with approved audio**. Click **Render shot**. The model receives the same WAV you approved. With a music project, upload dry vocals for a singing shot and attach the instrumental at the project level.
4. Watch the clip at normal speed. Use **Check opening** and **Check ending** to look at the eyes, face shape, and texture. Listen for visible mouth closures on sounds such as *m*, *b*, and *p*. Approve the picture if you are happy with the take. If the standard model hits memory limits, try a 2-second test or the Draft resolution first.
5. For the rest of the episode, **Prepare missing voices** generates the remaining lines. Approve each line, then choose **Render missing shots in order** to generate one clip at a time. The silent hand insert needs no approved voice. Review and approve the remaining pictures. Under **Project and export**, choose 720p or 1080p and export the MP4 and timed SRT.

## Working with your own characters

Create a character once and add up to eight references. For a speaking shot, assign the speaker, choose the matching angle from **Saved reference for this speaker**, or upload a composed scene image. For dialogue, use a separate close-up for each speaking turn. The **On-screen cast and blocking** section lets you add silent scene partners and write individual actions. For a wider two-person shot, upload a still with both people arranged as you want in the frame.

Each native generation uses the chosen starting image. For a continuous movement from the same angle, start from the previous shot's final frame. For a reverse angle or a change in framing, pick a fresh reference. You can lock the end of an MLX shot with an ending reference, though forcing significantly different poses can increase drift.

To bring in an already animated shot, use **Import rendered video** and set **Video in** for the desired start. The imported footage must cover the selected duration. Director combines it with the approved line. Use a speech-synchronized source, because an import alone does not move a character's lips. **Download shot package** bundles the cue, image references, approved WAV, and any attached driving performance for a compatible renderer. Local MLX consumes the WAV and image, while the driving video travels in the package for a performance renderer.

## What still needs the Mac test

The app, actual Kokoro speech generation, imported moving clips, shot review, and 1080p export were tested. The MLX integration was tested up to the renderer invocation with a controlled substitute for the video computation. Real Metal inference, mouth accuracy, identity retention, and render time on your M3 still need measurement. 1080p is an export size. Native generation quality depends on the selected model and resolution. Higher Precision Q8 is optional. Test standard MLX first on the 16 GB Mac.

See **CREATOR_RESEARCH.md** for the production decisions and **PROGRESS.md** for what was verified and where a future session should resume.

## Audio timing update

New shots use standard LTX 2.3 MLX. Shots added after the first start from the previous shot’s ending frame by default. Change Starting frame to supply a new angle. The editor flags common cut instructions that conflict with a previous-shot reference. Saved shot settings are retained.

Set the dialogue start, latest end, volume and fade on the shot. Recording trim selects what part of the uploaded recording to use. After an audio edit, prepare and approve the new WAV before rendering. The same approved WAV drives the model and export. Set music start, end and volume in Project and export. The Director soundtrack plays once.
