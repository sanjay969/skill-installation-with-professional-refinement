#!/usr/bin/env bash
# Regenerates every sound in this folder with ffmpeg (synthesized: no downloads, no licences).
set -e; cd "$(dirname "$0")"
ffmpeg -loglevel error -y -f lavfi -i "anoisesrc=c=brown:a=0.6:d=50:r=48000" -af "lowpass=f=600,highpass=f=60,volume='0.6+0.4*sin(2*PI*t/7)':eval=frame,aformat=channel_layouts=stereo" wind.wav
ffmpeg -loglevel error -y -f lavfi -i "sine=f=4300:d=30:r=48000" -af "volume='if(lt(mod(t,0.9),0.12),0.25*(0.5+0.5*sin(2*PI*t*28)),0)':eval=frame,aformat=channel_layouts=stereo" crickets.wav
ffmpeg -loglevel error -y -f lavfi -i "anoisesrc=c=pink:a=0.8:d=0.9:r=48000" -af "bandpass=f=900:w=1200,afade=t=in:d=0.15,afade=t=out:st=0.2:d=0.7,aformat=channel_layouts=stereo" whoosh.wav
ffmpeg -loglevel error -y -f lavfi -i "sine=f=880:d=0.25:r=48000" -af "afade=t=out:d=0.25,aformat=channel_layouts=stereo" pop.wav
ffmpeg -loglevel error -y -f lavfi -i "sine=f=330:d=0.5:r=48000" -af "afade=t=out:d=0.5,volume=0.7,aformat=channel_layouts=stereo" fizzle.wav
ffmpeg -loglevel error -y -f lavfi -i "anoisesrc=c=pink:a=0.6:d=3:r=48000" -af "highpass=f='200',lowpass=f=3000,volume='t/3':eval=frame,afade=t=out:st=2.85:d=0.15,aformat=channel_layouts=stereo" riser.wav
ffmpeg -loglevel error -y -f lavfi -i "sine=f=48:d=2.5:r=48000" -af "afade=t=out:d=2.5,volume=1.4,aformat=channel_layouts=stereo" boom.wav
pad() { ffmpeg -loglevel error -y -f lavfi -i "aevalsrc='0.18*sin(2*PI*$1*t)+0.14*sin(2*PI*$2*t)+0.11*sin(2*PI*$3*t)+0.08*sin(2*PI*$4*t)+0.05*sin(2*PI*$1*2.003*t)':d=$5:s=48000" -af "volume='0.75+0.25*sin(2*PI*t/5)':eval=frame,lowpass=f=1800,aecho=0.8:0.7:600|1100:0.3|0.2,afade=t=in:d=2,aformat=channel_layouts=stereo" $6; }
pad 110 164.81 261.63 329.63 36 pad_minor.wav     # A minor: the setup
pad 110 164.81 277.18 440 14 pad_major.wav        # A major: the payoff
