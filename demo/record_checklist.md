# Recording checklist

Before recording
- [ ] Fresh run id; `STOP.json` absent; BAND room shows exactly four seats.
- [ ] No API keys, tokens, real names or private paths visible (check terminal prompt, window titles, BAND account menu).
- [ ] "FICTIONAL DATA" badge ready as a permanent overlay.
- [ ] Screen recorder at 1920x1080, 30 fps; record the BAND window, the terminal with `band-watch`, and the editor separately.

During the real run
- [ ] Post the kickoff text once. Do not touch the room afterwards (stopwatch on). Pressing Interrupt/Stop in BAND counts as a human intervention — log it.
- [ ] Keep the BAND room export and `runs/<id>/` as evidence (`experiments/`).

Export (target well under 300 MB for 5:00; 300 MB over 300 s is 8 Mbit/s, so aim for 3–6 Mbit/s)

    ffmpeg -i raw.mov -vf scale=1920:-2 -r 30 -c:v libx264 -crf 24 -preset veryfast \
           -c:a aac -b:a 128k -movflags +faststart demo.mp4
    ffprobe -v error -show_entries format=duration,size -of default=nw=1 demo.mp4

- [ ] duration ≤ 300 s, size ≤ 300 MB, plays in a browser, captions readable on a phone.
- [ ] Upload the file itself (a link is not accepted as the video, per the brief you were given — verify on the submission form).
