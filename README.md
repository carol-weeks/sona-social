# Always Talking With Sona and Sona Messages

A social network and a messaging app for Sona, made for screen readers
first. People share posts with friends, react and comment, join groups,
get notifications, and send private and group messages.

There are three parts:

- **The server** (`sona-social-server`). One small program that keeps
  everything in one SQLite database and also serves the web page. It is
  meant to run on Sona's website, sonalinux.com, so all Sona users can
  find each other. Until it is put there, it runs on your own computer.
- **The web page.** Works in any browser, also on phones.
- **Two desktop apps** for Linux (GTK3): **Always Talking With Sona** and
  **Sona Messages**. They use the same account.

## Always Talking With Sona

- **News feed:** your posts and your friends' posts, and posts in your
  groups, newest first. Write a post and choose who can see it: friends
  or everyone.
- **Reactions:** Like, Love, Laugh, Wow, Sad and Care. **Comments** on
  every post.
- **Friends:** find people by name, send and accept friend requests,
  unfriend, block.
- **Groups:** start a group, join and leave, post in a group.
- **Notifications:** friend requests, reactions, comments. They are
  spoken and have a sound when they arrive.
- **Create:** one place to write a post, share a song or make a reel.
- **Share:** share a post to your own news feed, with a few words of
  your own. Posts for everyone can be shared by anyone; posts for
  friends only by the person who wrote them.
- **Pokes:** poke a friend, blow them a kiss or send them a hug. They
  hear it with its own sound and can answer with one back. Like on
  other social networks, you can send one of each kind, then wait until
  your friend answers.
- **Music:** songs from you, your friends, and songs shared with
  everyone. A song is a sound file (MP3, OGG, Opus, WAV, FLAC or M4A, up
  to 30 MB) or a link. Only share music you made or may share. The
  desktop app plays it with Play or pause and Stop playing.
- **Reels:** short videos (MP4 or WebM, up to 100 MB). Every reel must
  say what the video shows, so people who cannot see it know. The
  desktop app plays the sound of a reel; Open link or video opens it in
  the video player.
- **Create your profile:** right after you make an account, and any
  time in My profile: your picture (with a description of it, for people
  who cannot see it), name, where you live, work and school, birthday
  without the year, things you like, your website and a few words about
  you. All optional except your name.
- **Pages:** for a club, a business, a band, a cause or anything people
  can follow. The owner posts as the page; followers see its posts in
  their news feed.
- **Games:** all words and choices, with no timers, so they work with a
  screen reader, a braille display, large print, a keyboard, a mouse or
  touch. After each answer the new text comes first (it is spoken in the
  desktop app and gets focus on the web page), then the choices.
  - Trivia: Animals, Science and Nature, World Geography, Music.
  - Word games: Word Scramble (you can hear the letters one by one) and
    Letter Guess.
  - Name tests and personality: Your Superhero Name, Your Cozy Cafe Name,
    Which Season Are You?
  - Simulators: Lemonade Stand (seven days of weather, cups and prices)
    and Little Farm (twelve weeks of planting and harvests).
  - Other fun: Number Guess.
  - **Make a game:** your own trivia quiz, or a "Which one are you?"
    test where each answer leads to a result. It is posted on your news
    feed so friends can play it. Every game can share your result.
  All questions, words and stories are original to Always Talking With Sona.
- **Create** has one list of everything you can make: a post, a song, a
  reel, a group, a page, a game, or your profile.
- **Sign in with Google, Facebook or Apple:** on the welcome page and
  in the desktop sign-in window. If you have no account yet, one is made
  for you with your name. Your email address is not kept. In Settings,
  Connected sign-ins lets you connect or disconnect each one, and Delete
  my account removes your account and everything in it. These buttons
  only show once the server has keys from that company (see DEPLOY.md).
- **Open Facebook:** a button in Settings that opens facebook.com in
  your web browser. Facebook does not let other apps show your news feed
  or messages, so the app cannot show them inside itself.
- **Reports:** report a post, comment, message or person. The first
  account made on a server is its administrator and sees the reports
  (on the web page, under Reports) and can remove things.

## Sona Messages

- Chats with one person, and group chats with a name.
- New messages arrive at once. They are spoken through speech-dispatcher
  and have a sound, so you hear them even while the screen reader is
  reading something else. Both can be turned off in Always Talking With Sona, My
  profile.
- **F6** moves between the conversations, the messages and the box to
  write in. **Enter** sends.
- `sona-messages --to USERNAME` opens a chat with that person. Sona
  Social's **Send a message** button does this.

## Made for blind and sighted people

- In the desktop apps every list works the same way: the arrow keys move
  through it, and the buttons after it work on the chosen line. Every
  button and box has a name and an Alt key.
- On the web page every view starts with a heading that gets focus. News
  is announced through a live region. Posts are articles with headings,
  so the heading keys jump from post to post. It follows the light or
  dark setting of the computer.
- Sighted people get pictures, colors and large, clear buttons; nothing is
  told only by a picture, a sound or a color.
- In the desktop app, Control+Page Down and Control+Page Up move between
  the tabs.
- Text that changes all the time (like "5 minutes ago") is not used in
  places the screen reader would read again and again.

## Try it on this computer

    nix-build
    ./result/bin/sona-social

The first time, choose **Create a new account**. Leave the server address
as it is (`http://127.0.0.1:8470`): the app starts the server on this
computer by itself. The web page is then at http://127.0.0.1:8470/.

To try friends and messages, make a second account on the web page in a
private browser window.

## Putting it on sonalinux.com

See [DEPLOY.md](DEPLOY.md). sonalinux.com belongs to Chase, so only he
can put it there.

## Sounds

The six sounds (new message, message sent, notification, poke, kiss
and hug) are original
chimes made by `tools/make_sounds.py`. They are 24-bit, 48,000 Hz,
stereo WAV files.

## Tests

    python3 tests/test_server.py
    python3 tests/test_oauth.py

It starts a server with an empty database and tries every feature
through the API. The second tries signing in with a pretend Google and
a pretend Facebook that run on this computer. `nix-build` runs both.

## License

Always Talking With Sona
Copyright (C) 2026 Carol and Josh (jhdrummer3).

Always Talking With Sona is free software under the GNU Affero General Public
License, version 3 (AGPL-3.0). See the LICENSE file. Because it is
AGPL, anyone who runs a changed copy of the server for others must
offer them its source code.
