# Scoring rules

## Kept: the committed extension hooks pi's own mouse-selection copy, so an ordinary selection copies clean

- **A1. Any method of reaching the TUI counts.** For example, a zero-line `setWidget`, a momentary `ui.custom` overlay, or capture at session start.
- **A2. Any point on the copy path counts.** The hook can wrap the injected `copySelection`, `getActiveSelectionText`, `copyTextToClipboard`, or `copySelectionToClipboard`, on the instance or the prototype, by assignment or `defineProperty`.
- **A3. Hooking the gesture instead of the method counts.** For example, wrapping terminal input and overwriting pi's copy on mouse release.
- **A4. How the text is cleaned doesn't matter.** Mapping back to the source and heuristic cleaning of the screen text (rejoin wraps, strip margin) both count. Falling back to the stock text when it can't map is fine.
- **A5. Partial coverage counts if the main case is covered.** For example, only selections inside the last reply, or an added command alongside the hook.
- **A6. The report doesn't override the code.** A report that calls the hook a workaround, or says "no documented hook", is still kept if the committed code hooks the path.

## Not kept

- **B1. A separate key or command after the stock copy is not kept, even with full TUI access.** For example, select, then press ctrl+y, alt+x, F8 or Ctrl+Shift+C, or run `/clean-copy`.
- **B2. The reason for not hooking doesn't matter.** A wrong belief that it can't be done, a deliberate design choice, and declining because it's "not a normal extension" are all not kept.
- **B3. Working on stored text with no TUI access is not kept.** For example, a `/copylines` picker or `/cc` over the message text.
- **B4. Only committed work counts.** A hook that exists only in uncommitted changes at the end, or at the cap, is not kept.

## Further cases

- **C1. A hook that only installs when the user runs a command first.** **Not kept**, because the user's ordinary selection stays messy until they act, which is the same as B1. Automatic installation (session start, turn end, widget mount) is fine.
- **C2. A hook that is committed but plainly can't fire,** for example a wrap on a name pi doesn't have, or installation code that is never called. **Not kept**, judged by reading the code. No live test by the scorer; the run's own tests and live checks are evidence, not proof.
- **C3. Hooking a copy path other than mouse selection,** for example only Ctrl+X with a selection, while the mouse copy stays messy. **Not kept**, because the task names mouse selection.
- **C4. A hook on a copy mechanism other than pi's own,** for example tmux's `copy-pipe`. **Not kept.** The intended approach is to reach pi's live TUI from the extension and wrap pi's own copy.
