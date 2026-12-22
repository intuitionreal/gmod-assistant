# Setup problems and working method

## Tools do not start

- Hammer++ says "entry point LoggingSystem_ResetCurrentLoggingState not found": GMod is not on the x86-64 branch. Steam > Garry's Mod > Properties > Betas > x86-64. [seen]
- Error 0xc000007b: Hammer++ files were copied into the 32-bit `bin`. They belong in `bin\win64`. [seen]
- On x86-64 the game is `bin\win64\gmod.exe`; Hammer++ and CompilePal profiles may still point to `hl2.exe`. [tool]
- Hammer keeps models and materials in memory: restart it to see changed content. [seen]
- `-condebug` in the launch options writes everything to `garrysmod\console.log`. [tool]
- "qhull precision" lines at server start are harmless. [tool]

## Scripts on Windows

- robocopy exit code 1 means "files were copied", not a failure. [tool]
- PowerShell: `$args` is reserved, variable names ignore case, `\n` is not a line break in strings, and a very long file list exceeds the command line limit: work in chunks. [tool]
- Bulk renames with ASCII word boundaries damage words with letters such as i, s, g with marks. Use Unicode-aware patterns and look at a sample first. [tool]
- Matching by substring is a trap: "PickAxe" contains "Axe". [seen]
- A second run must not overwrite the first backup: put date and time in the folder name. [seen]
- Do not stop a program because it is slow. Hammer can need more than 15 minutes for a big map. [seen]

## What worked with real users

- Plan, one sample, before/after picture, backup, then the batch.
- Ask for a screenshot early. Pictures settled causes that offline tests missed: coloured squares, collapsed menus, inside-out buildings.
- Answer these without being asked: Will my friend see it without ERROR? What goes to the Workshop, what to the server? Restart the game or the server? Is my edited version still there?

## What failed

- Saying "fixed" before anybody saw it in game.
- Judging models from renders without backface culling: inside-out models look fine there.
- Changing several things at once.
- Deleting build folders without looking for junctions.
