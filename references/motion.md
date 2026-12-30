# Movement (read before writing shots.py)

Everything eased with the same curve looks weightless, and a camera glued to its subject looks like a screensaver. scripts/motion.py has the curves, the chasing camera and the shake; its docstring shows the calls.

## Plan each shot in one line

Write it in the storyboard: **what moves, what it does before and after, and how the camera finds out.**
"Nose lifts for a third of a second, one wing drops, then it dives; the operator loses it and swings down after it."

## Objects

- **Before**: a short hesitation or pull back the other way (windup, or a few hand-set frames), 0.2-0.4 s.
- **During**: the right curve. Dropping things gain speed (fall), braking things arrive slowly (glide), latched or sprung things overshoot (spring). ease is for calm moves only.
- **After**: nothing stops dead. Add recoil on the thing that was hit, smaller and later on whatever is attached to it (wings bend, cables swing, dust lingers and is dragged along).
- Repeated parts start at different times (stagger): wheels, doors, buttons, people in a crowd.
- Big things swing slowly (recoil at 1-2 Hz), small things fast (4-8 Hz). Get this wrong and an airliner looks like a toy.
- Contacts are the exception: a fingertip on a button follows the button exactly, without a spring.

## Camera

- One idea per shot: chase, stand and pan, push in, pull back, orbit. Neighbouring shots use different ones.
- Let it react: Follow behind the subject instead of adding an offset to its position. Check stills at the fastest moment: a lag that is too long loses the subject.
- Prefer things coming at or past the camera over a side view travelling along with them: size change reads as speed.
- hits on the frame of an impact, handheld 0.3-0.5 for calm shots and up to 1.2 for panic. No shake on screens, maps and small text.
- Roll a few degrees with a bank or a fall, and let it level out when the danger is over.
- focus only for close-ups; miniature-like blur makes large things look small.
- Keep it above the ground: a low camera that also sinks ends up under the runway.

## Motion blur

"motion_blur": 0.4 in project.json, for the video or one shot (0.3-0.5; leave out for none; the draft never has it).
Turn it off ("motion_blur": 0) for screens with small text, and for shots that move things back to the start of a loop
(trees passing a car, a treadmill road): the jump is drawn as a streak across the frame.

## Checking without watching

Render every third frame small and tile them in order: the subject stays in frame, its size or angle changes, the action starts late enough to be seen. Then ask the user to watch it: smoothness cannot be judged from stills.
