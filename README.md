<p align="center">
  <img src=".github/readme/hero.webp" width="100%" alt="AI Reel Studio. Say it. Film it. Or just think it. Your AI agent makes the video.">
</p>

<h1 align="center">AI Reel Studio</h1>

<p align="center">
  Give your AI agent a voice note, a video of yourself, or one idea.<br>
  Get back a finished vertical video for Reels, Shorts and TikTok.
</p>

<p align="center">
  <a href="https://github.com/tanmayybuilds/ai-reel-studio-skill/stargazers"><img src="https://img.shields.io/badge/%E2%98%85_star_it-ffc72e?style=for-the-badge" alt="Star it"></a>
  <img src="https://img.shields.io/badge/Mac_and_Windows-3f9bf0?style=for-the-badge" alt="Mac and Windows">
  <img src="https://img.shields.io/badge/no_paid_video_tools-ff86b6?style=for-the-badge" alt="No paid video tools">
  <a href="LICENSE"><img src="https://img.shields.io/badge/MIT-35c9a3?style=for-the-badge" alt="MIT licence"></a>
</p>

## Start

Paste this into your AI agent:

```text
Download https://github.com/tanmayybuilds/ai-reel-studio-skill and set up my video studio.
```

Or install it as a skill, then write **"Set up my video studio."**

```bash
npx skills add tanmayybuilds/ai-reel-studio-skill
```

<details>
<summary>Prefer to download it yourself?</summary>
<br>

[Download the zip](https://github.com/tanmayybuilds/ai-reel-studio-skill/archive/refs/heads/main.zip), unpack it, open the folder in your agent and write "Set up my video studio."

</details>

It works with agents that can run commands on your computer, such as Claude Code, Codex, Cursor, Gemini CLI and Copilot.

<img src=".github/readme/setup.webp" width="100%" alt="The setup as a chat: Windows or Mac, what you want to make, the list of tools with reasons, your yes, and then the style.">

The agent asks one question at a time, starting with **Windows or Mac?** You see every tool and what it does for you. Nothing is installed until you say yes.

## Three ways in

<img src=".github/readme/ways.webp" width="100%" alt="Only your voice: it makes the whole picture. A video of you: it does the whole edit. Only an idea: it writes, speaks and makes it.">

| You give | It does |
| --- | --- |
| **Only your voice** | Cuts the recording and builds the whole picture around it |
| **A video of you** | Picks the best takes, cuts, zooms, blurs the room, adds captions, graphics and sound |
| **Only an idea** | Writes the script, speaks it in a free voice you choose or a copy of your own, and makes the video |

## Six styles, or your own

Every clip here was made with this skill. Click one to see how it works.

<table>
<tr>
<td width="33%" valign="top"><a href="styles/01-mascot-desk.md"><img src=".github/readme/tile1.webp" width="100%" alt="Mascot Desk, moving preview"></a><br><sub>Best for tips, problem and solution, small businesses.</sub></td>
<td width="33%" valign="top"><a href="styles/02-cartoon-city-news.md"><img src=".github/readme/tile2.webp" width="100%" alt="Cartoon City News, moving preview"></a><br><sub>Best for news, money, product launches.</sub></td>
<td width="33%" valign="top"><a href="styles/03-build-up-3d.md"><img src=".github/readme/tile3.webp" width="100%" alt="Build-Up 3D, moving preview"></a><br><sub>Best for funny escalation, before and after, features.</sub></td>
</tr>
<tr>
<td width="33%" valign="top"><a href="styles/04-dark-ui-walkthrough.md"><img src=".github/readme/tile4.webp" width="100%" alt="Dark UI Walkthrough, moving preview"></a><br><sub>Best for apps, websites, AI tools, tutorials.</sub></td>
<td width="33%" valign="top"><a href="styles/05-line-art-story.md"><img src=".github/readme/tile5.webp" width="100%" alt="Line-Art Story, moving preview"></a><br><sub>Best for stories, lessons, motivation, history.</sub></td>
<td width="33%" valign="top"><a href="styles/06-toon-world-saga.md"><img src=".github/readme/tile6.webp" width="100%" alt="Toon World Saga, moving preview"></a><br><sub>Best for how something started, big ideas, science.</sub></td>
</tr>
</table>

**Want your own look?** Send a reel you like. The agent studies its cuts, text, colours, camera and sound, then builds a style for you. The graphics use **your** logo colour.

## It does the boring part

<img src=".github/readme/line.webp" width="100%" alt="An editing timeline that fills itself: takes, captions, graphics, camera, sounds and music.">

- **Takes:** finds the best version of every line and cuts the mistakes and pauses
- **Captions:** each word appears when you say it
- **Graphics:** charts, characters, real web pages and 3D scenes, timed to your words
- **Sound:** effects and music that go quiet while you speak

You approve a storyboard in your browser before the final video is made.

## What you need

- A Mac with macOS 13 or newer (Intel Macs: macOS 14), a PC with Windows 11 or Windows 10 (version 1809 or newer), or Linux
- 8 GB of memory (16 is nicer)
- 1 to 6 GB of free space, depending on what you choose (6 with a copy of your own voice, which does not work on Intel Macs)
- An AI agent that can run commands on your computer
- Python 3.8 or newer to start (most Macs and Linux computers have it; the agent helps you if not)

**Tested so far:** an Apple-chip Mac, and GitHub's Windows Server 2025 machines without a graphics card. **Not yet:** home PCs with Windows 10 or 11, Windows on ARM, Intel Macs and Linux. If you try one of those, [tell us how it went](https://github.com/tanmayybuilds/ai-reel-studio-skill/issues).

## Questions

<details>
<summary><b>Is it really free?</b></summary>
<br>

Yes. The skill is open source and every tool it installs is free. You need an AI agent, and that may have its own plan or limits.

</details>

<details>
<summary><b>Does my footage leave my computer?</b></summary>
<br>

The editing, speech recognition and voices run on your computer. The tools go online to install themselves, open pages you want to show, and download references you send. Your AI agent works with its own provider and can see what it looks at while editing.

</details>

<details>
<summary><b>Can it use my own voice?</b></summary>
<br>

Yes, from about 30 seconds of recording. It is slow without a good graphics card, and it does not work on Intel Macs. Copy only your own voice, or a voice whose owner said yes.

</details>

<details>
<summary><b>Will it change my original files?</b></summary>
<br>

No. It works on copies, and every export gets a new number.

</details>

<details>
<summary><b>Which music can I use?</b></summary>
<br>

The skill can make simple background music itself. If you add your own, use only music you have the right to use. For trending songs, add them inside the app when you post.

</details>

## Help make it better

Something broke? [Open an issue](https://github.com/tanmayybuilds/ai-reel-studio-skill/issues) and say which computer you use. Made something with it? Show it there too.

If it saved you an evening of editing, **[give it a star](https://github.com/tanmayybuilds/ai-reel-studio-skill)** so more people find it.

## Licence

MIT, by [Tanmay Chaudhary](https://github.com/tanmayybuilds). See [LICENSE](LICENSE). Other tools and their licences are in [THIRD-PARTY.md](THIRD-PARTY.md).
