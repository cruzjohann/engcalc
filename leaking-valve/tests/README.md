# Checks of the leaking valve demo

These scripts test the [leaking valve demo](https://cruzjohann.github.io/engcalc/leaking-valve/).
They run the calculation file of the page, `../model.js`, so they test what you use in the browser.
The method is in the paper
[Pressure Oscillation from a Leaking Valve](https://cruzjohann.github.io/engcalc/paper/Leaking_Valve_Pressure_Oscillation_Cruz.pdf) (PDF).

| File | What it does |
| --- | --- |
| `check_model.py` | The calculation: growth rate against the formula and the transfer matrix method, final pressure against the formula, a second program, bypass, water balance, accumulator, and the Bersimis No. 2 recording. |
| `independent_solver.py` | The second program. It is written separately in Python, shares no code with the page and treats friction in another way. |
| `check_page.py` | The page itself in a browser: numbers on the screen, settings, bypass, accumulator, keyboard, links and seven screen widths. |
| `run_model.js` | Runs `../model.js` in Node for `check_model.py`. |
| `bersimis.csv` | Pressure swing at Bersimis No. 2, read from the figure printed in Chaudhry, *Applied Hydraulic Transients*, 3rd ed., p. 249 (Abbott, Gibson and McCaig, 1963). Reading error about 1.5% of static pressure. |

## Results

Full output: [`results.txt`](results.txt). Growth rates are per 1,000 s.

| Check | Result |
| --- | --- |
| Growth rate without friction against the formula, 18 settings | Largest difference 0.0004 |
| Growth rate with friction against the transfer matrix method, 6 settings | Largest difference 0.13 |
| Growth rate shown on the page against Table 4 of the paper, 30 settings | All agree to the printed digit |
| Final pressure without friction against the formula, 36, 40 and 45% closed | 1.629, 1.866 and 1.975 × static in both |
| Final pressure of the example line with 20, 40 and 80 steps along the pipe | 1.769, 1.769 and 1.769 × static |
| Highest pressure in 9 min against the second program | Example line 1.769 and 1.768, near Bersimis 1.399 and 1.389 × static |
| Swing left by a bypass that is too small, against the formula | 66.1% and 48.4% of static in both |
| Water that enters minus water that leaks, against the water stored in the pipe | Agree within 0.01% |
| Model against the 20 readings from Bersimis No. 2 | Rms difference 3.6%, largest 7.0% of static. The gap and leak were chosen to follow the readings. (The paper uses 80 steps along the pipe and gives 3.5% and 6.4%.) |
| The page in a browser | 37 of 37 pass |

The comparison with Bersimis shows that the model can grow at a similar rate to a similar size.
It does not validate the model for that plant.

## Running

```
pip install numpy playwright
python3 check_model.py
python3 check_page.py
```

You also need Node, and for `check_page.py` a browser (`playwright install chromium`).
Without a connection to the web, install `katex@0.16.9` with npm and give the folder:
`python3 check_page.py path/to/node_modules`.
