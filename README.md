<p align="center"><img src="docs/logo.png" width="256" alt="Wailmaw logo"></p>

# Wailmaw

*It calls for help with a human voice. Do not go to it.*

A horror mod for Minecraft 1.21.1 on NeoForge. On some nights something stands behind a tree near your home. It watches you, cries for help and hides when you look.

[Changelog](CHANGELOG.md)

## In-game Screenshots

<table>
  <tr>
    <td width="50%"><img src="docs/screenshots/behind-the-tree.jpg" alt="Behind the tree"><br>Behind the tree</td>
    <td width="50%"><img src="docs/screenshots/watching.jpg" alt="It watches"><br>It watches</td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/scream.jpg" alt="It has seen enough"><br>It has seen enough</td>
    <td width="50%"><img src="docs/screenshots/chase.jpg" alt="Run"><br>Run</td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/leap.jpg" alt="Too slow"><br>Too slow</td>
    <td width="50%"><img src="docs/screenshots/swimming.jpg" alt="Water does not help"><br>Water does not help</td>
  </tr>
  <tr>
    <td width="50%"><img src="docs/screenshots/overgrown.jpg" alt="It has been in the forest for a long time"><br>It has been in the forest for a long time</td>
    <td width="50%"><img src="docs/screenshots/trophies.jpg" alt="Its skull on the wall and on a stick"><br>Its skull on the wall and on a stick</td>
  </tr>
</table>

## Features

- It comes on about one night out of three and is gone at sunrise.
- It notices you from up to 48 blocks away and gets behind a tree before you see it. It keeps the trunk between you and itself, and changes trees when you walk around it.
- Its cries for help are human. Nobody is there.
- Come too close, hit it or leave it no way out and it screams and runs. It is as fast as a sprinting player, stumbles, goes on on all fours and leaps.
- Glass, doors, fences and leaves do not stop it. Water does not either: it swims, dives and pulls itself up on the bank.
- When you sleep while it is around, one of your pets may not live to see the morning. You can bury what is left.
- 480 health. If you kill it, it leaves its skull and a music disc behind. The skull goes on the floor, on a wall or on two sticks to make the Wailmaw Maul.
- Blood, claw marks and remains as blocks for builders, in creative mode only.
- All sounds and the music were made for this mod.

## Requirements

| | Version |
|---|---|
| Minecraft | 1.21.1 |
| NeoForge | 21.1.x (built against 21.1.268) |
| Java | 21 |

No other mods are needed. It has to be installed on the server and on the clients.

## Installation

1. Install NeoForge 21.1.x for Minecraft 1.21.1.
2. Put the jar into the `mods` folder.
3. Live near trees.

## Settings

In game: *Mods* > *Wailmaw* > *Config*, or `config/wailmaw-common.toml`. You can change how often it comes, from how far it notices you, how loud and how often it cries, how fast and strong it is, whether it breaks blocks, what happens to pets, and how much blood it leaves.

What it can break is in the block tag `#wailmaw:smashable`, a data pack can change that.

## Commands

Operators (permission level 2):

- `/wailmaw summon` lets it come out of the forest tonight.
- `/wailmaw stalk` puts it behind a tree near you.
- `/wailmaw attack` makes it attack.
- `/wailmaw dismiss` sends it away.

## Building

```
./gradlew build
```

ModDevGradle downloads Minecraft and NeoForge. The jar is written to `build/libs/`. Java 21 is required.

## Reporting bugs

Open an issue here and attach `logs/latest.log`, please.

## Credits

Made with support from AI.

The spoken and sung lines were made with [Kokoro](https://huggingface.co/hexgrad/Kokoro-82M) (Apache 2.0) and [Pocket TTS](https://github.com/kyutai-labs/pocket-tts) by Kyutai (CC BY 4.0).

## License

All rights reserved, see [LICENSE](LICENSE).
