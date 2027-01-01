# ADR-0071 — GUI direction: everything the library draws can be changed, by the developer and by the end user

Status: accepted as direction (2027-01-01; request of the project owner, REQ-OWNER-016). Nothing is scheduled: epic E24.2 stays in the deferred phase P24
until the owner schedules it (confirmed by the owner on 2027-01-01: direction only, no work now). Names and signatures below are a sketch; the specification task of E24.2 fixes them.
Revisit: when T058, T599s and T973 are done, and after the first rebuilt reference screen.

## Tóm tắt

Chủ dự án muốn thư viện giao diện cho **tuỳ biến tối đa, có cảm giác tự do**, và ít nhất phải dựng lại được
16 màn hình tham khảo của Agent Painter và 3 màn hình desktop của EON OS.

1. **Không có widget "đóng kín".** Nút, thanh trượt, bảng, node graph của thư viện chỉ dùng API công khai. Thứ gì thư viện vẽ được thì người dùng thư viện
   cũng vẽ được.
2. **Bốn mức tuỳ biến, chỉ trả giá cho mức đang dùng:** đổi token (màu, khoảng cách, chữ) → đổi style theo loại/trạng thái → thay một *phần* của widget
   (ví dụ chỉ núm của slider) → tự vẽ widget mới, kể cả bằng shader. Thay hình dáng không làm mất bàn phím, focus, undo, trợ năng.
3. **Bố cục, theme, phím tắt, menu, thanh công cụ đều là dữ liệu**, lưu file văn bản, xếp lớp: thư viện < ứng dụng < theme < workspace < người dùng cuối.
   "Khôi phục mặc định" là xoá mục ở lớp trên; cập nhật ứng dụng không làm mất tuỳ biến của người dùng.
4. **Mọi hành động là một lệnh có tên.** Nút, menu, phím tắt, bảng lệnh, script và AI agent cùng gọi một lệnh.
5. **Cách viết:** mô tả giao diện bằng hàm và khối lồng nhau trên dữ liệu thường của ứng dụng; thư viện tự nhớ trạng thái và chỉ vẽ lại phần đổi.
6. **Ngôn ngữ còn thiếu:** truyền tiếp `mut_view` nhiều lần (T599s), `v.push(x)`, `v[i]`, `for x in v` (T599t), `dyn Trait` (T058, T567–T569).
7. **EON OS** đòi thêm: kính mờ, phát sáng, tấm nghiêng 3D, cửa sổ nổi, và GUI chạy được khi *chính nó là* màn hình nền của hệ điều hành, không có Windows hay
   Linux bên dưới. Mẫu `glass.ax` đã vẽ được các hiệu ứng này bằng Axiom hôm nay, chỉ dùng CPU.
8. **Tốc độ là yêu cầu từ đầu (D7):** chỉ vẽ lại phần đổi, giữ sẵn ảnh nền đã làm mờ, GPU vẽ chính, CPU là dự phòng. Mã máy Axiom hiện chậm hơn C 6–10 lần ở loại việc này
   và `sin` chậm khoảng 130 lần: T798a, T798b, T461d.
9. **Tiêu chí xong:** 16 màn hình và 3 màn hình EON chạy thật bằng Axiom, và một người dùng cuối tự đổi được SCR01 thành SCR03 mà không sửa code.

## Context

- ROADMAP has one line for the GUI (E24.2). The corpus in `docs/base` contains no normative GUI design, so there is nothing to contradict.
- Reference: the 16 screens in `D:\projects\agent_painter\docs\base\designs\mockups` (outside this repository; `SELECTION.md` there lists the shared tokens). That
  product plans Rust with egui and wgpu today. The pictures are generated: they differ in details and contain misspelt labels, so they are a list of
  abilities, not a pixel reference.
- "User" means two people: the developer who writes an application in Axiom, and the end user of that application. SCR03 and SCR16 are about the second.

### What the 16 screens need

| Ability | Screens |
|---|---|
| Docked panels: split, join, tabs, drag with drop target, close, lock; named workspaces with presets, save, reset | 01, 03, all others as fixed layouts |
| Node graph: pan, zoom, wires coloured by type, widgets and pictures inside nodes, minimap, groups | 01, 03, 05, 08, 09 |
| 3D viewport drawn by the application, with widgets, gizmo and brush cursor on top | 01, 03, 04, 06, 07, 08, 10, 11 |
| 2D canvas of its own: UV islands, histogram, chromaticity diagram, texture preview | 05, 07, 09, 14 |
| Inspector: sliders with numbers, numeric fields with units, colour, drop-down, switch, sections that fold | 01, 03–11, 13, 14, 16 |
| Tree with icons and per-row buttons; sortable table with progress; large picture grid with filter tags | 01, 02, 04, 10, 11, 12, 15 |
| Chat with a plan, approval buttons, streamed text | 01, 03, 11 |
| Theme, density, accent colour, interface scale, font size, icon style, language, key map, pen pressure | 16 |
| Long work with progress and cancel | 10, 15 |

### What the EON OS desktop needs as well

Reference: three pictures in `D:\projects\os` (`EON OS_ Thành phố tương lai lơ lửng.png`, the same file as `screen.png`; `Giao diện máy tính EON tương lai.png`;
`Giao diện tương lai EON Beyond Today.png`). They show a whole desktop, not one application.

| Ability | Seen in |
|---|---|
| Frosted glass: a panel shows what is behind it, blurred and tinted, over a moving or still background | every panel |
| Gradient borders, soft shadow, outer glow that follows a shape, reflection | panels, active workspace, dock |
| Panels turned in space, in a row or around a stage, still clickable | workspace switcher |
| Free windows: move, resize, stack, focus, minimise to the dock | files, browser, monitor |
| Dock, side bar, search field over everything, notifications, clock and status icons | all three |
| Ring gauges and live graphs; calendar; music player; weather; assistant with pictures in the answer | widgets |
| Content of other programs inside a window | browser, video |

## Decision

### D1 — No sealed widget
Every widget of the library is written with the public interface only and lives in a package of its own on top of the core. A check in CI builds the widget
package as an outside package; it fails when a widget uses something a user cannot use. This is the one rule that keeps the freedom real over time.

### D2 — Four levels, each one keeps what is below it

| Level | What the user changes | Who can do it | Example |
|---|---|---|---|
| 1 Token | named values: colour, space, radius, font, duration | end user, developer | accent from violet to cyan |
| 2 Style | the look of a kind, a variant, a state, one place | end user, developer | tabs as pills (SCR01) or underlined (SCR03) |
| 3 Part | one named part of a widget, drawn or built differently | developer, plug-in | slider filled behind the number (SCR09) |
| 4 Own widget | layout, input and drawing, with the 2D canvas or a shader | developer, plug-in | UV editor, chromaticity diagram |

Behaviour is separate from appearance: a slider is a behaviour (value, range, drag, keys, accessibility role, undo step) plus parts (`track`, `fill`, `thumb`,
`value`). Replacing a part keeps the behaviour. An own widget can use a behaviour alone.

### D3 — What the end user changes is data, in layers
Layout of windows and docks, theme, style rules, key map, menus and tool bars are values with a text form. Layers, lowest first: library, application, theme
package, workspace, end user. A lookup takes the highest layer that has an entry.
- Reset removes entries of the top layer; it never has to know the old value.
- Entries have stable names, not positions. After an update of the application an entry with an unknown name is kept in the file and ignored.
- These files are read as untrusted input: limits on size and depth, no code in them, and a broken file gives a message and the layer below, never a crash.
- A change shows at once. The library brings a *Customise* mode (pick anything on screen, see its name, tokens and rules, change them, save to a layer), which
  makes names and rules visible instead of something to remember (REQ-OWNER-014).

The application can lock a part (for example an approval button); by default everything is open.

### D4 — Commands
An action is a command with a name, a title, a condition and a function. Buttons, menus, keys, the command palette, scripts and an AI agent start commands the
same way. So a user can place any action anywhere, and bind any key. Undo is recorded at the command, in the application's document.

### D5 — The way of writing

| Option | For | Against |
|---|---|---|
| Immediate (egui) | shortest code, state stays in the application | layout in one pass, work every frame, weak accessibility and animation |
| Retained objects (Qt) | mature model, cheap when idle | state twice, objects that point at each other fight with ownership |
| Signals (SolidJS, Leptos) | small updates | new rules to remember (what is tracked), long-lived captures |
| **Described each time, kept inside (chosen)** | reads like immediate, state stays in plain structs; layout in two passes, idle costs nothing | the library needs names for things in lists |

The application gives a function that describes the interface from its own data. The library compares the description with the tree it keeps, and lays out and
draws only what changed. Identity comes from the place in the code plus a key in lists; a list whose items move without a key gives a clear message.
Work with huge content (1,284 assets, large graphs) describes only the visible part.

Sketch (needs T599s and closure parameter types taken from the call; it does not compile today):

```axiom
fn inspector(ui: mut_view<Ui>, m: mut_view<Material>) {
    ui.section("Surface", |ui| {
        ui.slider("Roughness", mut_view(m.roughness), 0.0..1.0)
        ui.slider("Metallic", mut_view(m.metallic), 0.0..1.0).part("thumb", diamond_thumb)
        ui.color("Base color", mut_view(m.base_color))
        if ui.button("Bake").clicked() {
            ui.run("bake.start")
        }
    })
}
```

### D6 — Ground
- **Drawing:** a 2D canvas (paths, gradients, shadows, clips, pictures, text) with two back ends from the start: the software one (exact pictures in CI, machines without
  a GPU) and the GPU one on P22. The viewport of the application is a texture or a render pass inside the same frame.
- **Layers and effects:** a panel can ask for the picture behind it (blur, tint, any shader), cast shadow and glow, and be placed in space; input follows the same
  transform. An effect is a style value, so an end user can change or turn off glass. Cost: the blurred background is kept while it does not change; with "less
  transparency", on battery or on the software canvas the same style falls back to a plain tint.
- **Two hosts:** as a guest the library opens windows of Windows, Linux or macOS. As the *host* it is the desktop itself: it owns the screen, and the windows are panels
  that show surfaces of other processes. The core therefore asks a small platform interface for a surface, input events, a clock and a clipboard, and calls no operating system directly; it
  builds without `std` parts that need one (REQ-OWNER-011). A foreign surface is only a picture: its process cannot read the screen or the keys of others.
- **Text:** shaping, font fallback, selection and input methods belong to the core, not to a later version. Test text is Vietnamese: `Xin chào thế giới`,
  composed and decomposed, typed with Telex through the input method of Windows.
- **Scale, several windows, accessibility:** any scale factor, panels that leave the main window, and an accessibility tree are in the core data model from the first
  version; adding them later would change every widget.
- **Plug-ins** use `std.component` (E20.7) with granted capabilities. Themes and layouts never need a plug-in.

### D7 — Speed is designed in, and measured from U1

A frame has 16.7 ms at 60 Hz and 8.3 ms at 120 Hz, for everything. Measured at 1280 x 720 on one thread (`_workspaces/reports/ui-speed/`): six glass panels take 156 ms in Axiom at `-O2` and 15.5 ms in C;
the blur of a whole picture 494 and 79 ms. So two things are needed, and neither replaces the other: better machine code (T798a, T798b, T461d), and a design that does not draw everything again, because even C misses the
frame on one thread.

1. **Draw only what changed.** Each frame has a list of changed rectangles; nothing changed means no frame. Slint does this in its software renderer.
2. **The GPU draws a few kinds of shapes:** rounded rectangle with border and gradient, shadow, glyph from an atlas, icon, picture, path. Each kind is one shader, and all shapes of a kind go in one call. GPUI, the library of the editor Zed, is built
   this way: a distance function for rounded rectangles, a formula instead of a blur for their shadows. Own shaders of the user (D2 level 4) are one more kind.
3. **Blur is kept.** The blurred background is made at a quarter of the size or less, and only again where the background changed. A moving window over a still wallpaper costs one lookup for each pixel.
4. **The software canvas** works in tiles on several threads with SIMD, as Vello CPU does (its authors report little gain above four threads), and uses a plain tint instead of glass by default.
5. **Describing and layout** have a budget as well: 2 ms for SCR03. No heap allocation in a frame in which nothing but the pointer moves.
6. From U1 on a test measures every step, and the numbers are part of each report. A step that misses its budget is not accepted.

## Proof on the language of today

`_workspaces/reports/ui-direction/`, compiler of `main` at `59554751`, interpreter and native `-O0`/`-O1`:
- `model.ax` runs: the layout is data, a user layer overrides a style, and one painter is replaced at run time (D2 level 3, D3).
- `nested_blocks.ax` runs: nested blocks that change the document (D5), but each pass-on is spelled `mut_view(*ui)`.
- `glass.ax` runs: frosted glass, gradient borders, shadow, glow, ring gauges, graphs and turned panels, on the processor only; `-O0` and `-O1` give the same picture
  (`glass.png`, 1280 x 720, check sum 757702231). It contains no text and no input. It takes 15.6 s at `-O1`: nearly all of it is
  `sin_f32` in the background; the effects themselves take 0.8 s. See D7.
- Refused today: `nested_blocks_wanted.ax` (T599s) and `vec_wanted.ax` (T599t). `dyn Trait` is refused too (T058, T567–T569); the library needs it for lists of different
  widgets, the application does not.

## Prior art: Blood

`github.com/anomalyco/blood` (MIT, created 2026-12-12, pre-alpha), its documentation as read on 2027-01-01. Nothing was run and no code is taken. Its `ui` package made the same choice as D5
(a `draw` function over plain state, keys for children, state kept inside), which is a useful second opinion.

| Point in Blood | For Axiom |
|---|---|
| `draw` only describes; clicks become values of a `Msg` enum that one function `on` applies | keep as an option beside D4: a command is the same idea with a name that an end user can bind |
| The same `draw` and `on` run in a test without a window, with a stand-in for GPU and fonts | adopt: U2 is accepted only with such tests |
| Checks of a laid-out frame: too small to hit, overlapping, cut off, low contrast, moving on hover | adopt in U3; they also answer "a free user can make an unusable screen": Customise mode can warn |
| `draw` may run several times for one frame, so it must not change anything | adopt and let the compiler help: the description gets the state as `view` |
| A container can be skipped by hand with a revision number; a forgotten change shows old content | avoid: one more rule to remember (REQ-OWNER-014); the library compares by itself |
| Most controls take the theme (`.Dark`, `.Light`) as an argument of each call | avoid: a theme is a layer that is looked up (D3), or the end user cannot change it |
| A `mut` parameter is passed on as often as needed, and the parameter of a block needs no type | the same wish as T599s |
| No `dyn`; closures with captures cannot be stored | its GUI works without both, so `dyn` (U0) is useful for Axiom but need not block U1 and U2 |

Rust libraries, read the same day: [GPUI](https://zed.dev/blog/videogame) and [Slint's partial renderer](https://github.com/slint-ui/slint/blob/master/internal/core/partial_renderer.rs) in the source, [Vello CPU](https://docs.rs/crate/vello_cpu/0.1.0/source/README.md) in its documentation.
Their speed was not measured here. Slint's code is under the GPL or its own licences: ideas only.

## Order of work (when the owner schedules E24.2)

| Step | Result | Needs |
|---|---|---|
| U0 language | the sketch above compiles | T599s, T599t, T058, T567–T569; for speed T798a, T798b, T461d |
| U1 window and software canvas | a window with text, pictures, scale factor, input on Windows and Linux | U0; not P22 |
| U2 core | description, kept tree, layout, focus, keys, input method, accessibility tree, commands | U1, T904–T907 (Unicode) |
| U3 style and parts | D2 levels 1–3, layers, text form, basic widgets | U2 |
| U4 workspaces | docking, several windows, presets: SCR03 | U3 |
| U5 rich widgets | node graph, colour, table, tree, grid, curves: SCR05, SCR12 | U3 |
| U6 GPU canvas and viewport | SCR04, SCR06 | U3, T971–T975 |
| U7 Customise mode, the remaining screens | acceptance below | U4–U6 |
| U8 desktop shell | the EON screens: first as one full-screen program on Windows and Linux, then as host without an operating system under it | U6; the host part needs the kernel work of REQ-OWNER-011 |

U1–U5 do not wait for the GPU phase. The owner keeps all of it in P24 for now.

## Acceptance of the direction
1. Each of the 16 screens exists as an Axiom program with working controls (viewport contents may be a picture), checked against its description file, and by
   picture comparison with its own approved output, not with the generated mockup.
2. Starting from SCR01, without changing code: dock the panels as in SCR03, change accent, density and tab style, move a command to another tool bar, bind a key,
   save, restart, get the same result, reset one item, then reset all.
3. The CI check of D1 is green.
4. Three widgets that the library does not have (UV editor, histogram, chromaticity diagram) are written outside the library.
5. The three EON screens exist as one full-screen Axiom program: windows move and stack over the glass, the workspace switcher turns and can be clicked, and the end user
   can change the wallpaper, glass strength, dock and side bar. The wallpaper is a picture file.
6. Budgets, to be confirmed by measurement in U2: no work while idle; 60 frames per second while dragging a split of SCR03 and while panning a graph of 1,000 nodes,
   and while dragging a glass window over the EON desktop with the GPU canvas.

## Consequences
- D1 makes the public interface larger and the first widgets slower to write.
- Names of parts, tokens and commands become a compatibility promise; the specification needs a rule for renaming.
- A very free end user can make an unusable screen: reset must always be reachable by a fixed key that cannot be rebound.
