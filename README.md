# Chimp

An agent can use Chimp to edit an image from the terminal and hand you a project with editable layers. Open the project to move a shape, rewrite a title or keep painting.

Chimp stands for **Clanker-human Image Manipulation Program**. It’s a fork of [GIMP 3.2.8](https://www.gimp.org/news/2026/11/02/gimp-3-2-8-released/).

## Try it

From the repository root, you can explore Chimp and check a plan with Python 3 alone. To run the plan, you’ll also need the built editor or [GIMP 3.2](https://www.gimp.org/downloads/) with Python plug-ins.

```sh
./chimp schema
./chimp validate examples/card.json
./chimp run examples/card.json
./chimp inspect card.xcf
./chimp open card.xcf
```

The [example](examples/card.json) creates two files in your current directory. `card.png` shows the result. In the layered project, `card.xcf`, select **Title** with the Text tool. You can change the words without moving any of the three squares.

The installed `chimp` command looks for the editor in the same directory. From a checkout, Chimp can also use your existing GIMP installation. If Chimp can’t find the editor, set `CHIMP_GIMP` to the full path of its graphical executable.

## Revise a project

Chimp reads the file on disk, so save any changes you made by hand before the next run. This plan moves the title and fades one square in a new copy of the project.

```sh
./chimp run - <<'JSON'
{
  "version": 1,
  "source": "card.xcf",
  "steps": [
    {"op": "layer", "target": "Title", "y": 110},
    {"op": "layer", "target": "Coral", "opacity": 60}
  ],
  "outputs": ["revision.xcf", "revision.png"]
}
JSON
```

`./chimp inspect card.xcf` lists the layers from top to bottom. In a plan, you can target a layer by name or by its numeric identifier. Use the number if two layers have the same name.

Chimp resolves paths relative to the working directory, even when the plan lives elsewhere. It refuses to replace existing files.

`./chimp validate` checks the plan’s structure against the schema without opening any images. When you run the plan, Chimp resolves layers and checks image bounds as it works through the steps. See [AGENTS.md](AGENTS.md) for the result format and tests.

## Build the desktop editor

Follow the [GIMP build guide](https://developer.gimp.org/core/setup/build/) to install the dependencies. Chimp keeps GIMP’s library, plug-in and engine filenames, so install it under a separate prefix.

```sh
git submodule update --init
meson setup _build --prefix="$HOME/.local/opt/chimp"
meson compile -C _build
meson test -C _build --suite chimp --print-errorlogs
meson install -C _build
```

The installer puts `chimp` in the `bin` directory under that prefix. Keep the library and Python environment from the build guide active when using a custom prefix.

## Contributing

People and coding agents are welcome here. Give new editing features a way to run without a display and a way for someone to inspect the result in the editor. Include a small reproducible plan with each change.

Chimp is independent of the GIMP project, so keep Chimp changes and bug reports in this fork. [GIMP’s original README](README.GIMP) describes the upstream project and its contribution rules. See [AUTHORS](AUTHORS), [LICENSE](LICENSE) and [COPYING](COPYING).
