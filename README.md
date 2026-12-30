# ASCII Studio

A desktop app that converts videos and images into ASCII art with real-time preview, audio sync, and MP4 export.

## Features
- Multiple character sets (Standard ASCII, Dense ASCII, Block, Braille, Kanji)
- Source RGB & custom color modes
- Quality presets (`Low` / `Medium` / `High` / `Max`) shared between preview and export
- Audio-synced playback & MP4 export with automatic audio muxing (`ffmpeg`)

## Download (Windows)
Download `ASCII_WS.exe` from the [Releases](../../releases) page.

## Run from Source
```cmd
pip install -r requirements.txt
python main.py
