# Checks of the Line Hydraulics Builder

These scripts test the calculation code of the
[Line Hydraulics Builder](https://cruzjohann.github.io/engcalc/hydraulics/), version 1.1.
They read the code straight from `../index.html`, the page that is published, so they test what
you use in the browser.

| File | What it checks |
| --- | --- |
| `check_formulas.py` | Friction factor, Hooper 2K fittings, reducers and expanders, valve coefficient (also choked), water properties and the pump curve, against the `fluids` and `CoolProp` libraries. |
| `check_features.py` | Single features against hand calculations: high points, orifice cavitation, choked valve, blocked-line pressure, efficiency and NPSH required along the curve, system curve, tank and pipe-point pressures, mixing of two fluids, stopped pumps and closed lines, and the refusal of bad inputs. |
| `check_networks.py` | Random networks against a second solver, flow by flow and pressure by pressure. |
| `independent_solver.py` | The second solver. It is written separately in Python with SciPy and shares no code with the page. |
| `check_ui.py` | The page itself in a browser: building, editing, cases, undo, groups, save and open, units, report, random use, and a phone screen. |
| `run_app.js` | Runs the page's calculation code in Node for the scripts above. |

## Results

Full output: [`results.txt`](results.txt).

| Check | Result |
| --- | --- |
| Friction factor, fittings, reducers and expanders against `fluids` | Agree to better than 1 part in 10⁹ |
| Valve coefficient against `fluids`, 200 valves, 66 of them choked | Within 0.006 % (`fluids` uses rounded unit constants) |
| Water properties against CoolProp, 1 to 96 °C | Density 0.002 %, viscosity 0.05 %, vapour pressure 0.1 % |
| Single features against hand calculations | 38 of 38 pass, including 28 bad inputs refused |
| 1,000 random networks against the second solver | 992 compared: 10,986 flows within 0.000004 m³/h, 21,972 pressures within 0.0002 kPa |
| The page in a browser | 46 of 46 pass, including 700 random actions |

Of the 8 networks not compared, the second solver did not converge on 7. The page itself marked the
other one as having no single steady answer, because two different fluids meet there and the
direction of flow depends on which one fills the line.

## Running

```
pip install numpy scipy fluids CoolProp playwright
python3 check_formulas.py
python3 check_features.py
python3 check_networks.py 1000 21
python3 check_ui.py
```

You also need Node, and for `check_ui.py` a browser (`playwright install chromium`).
`check_networks.py` takes the number of networks and a seed; 1000 networks take about 10 minutes
on two processor cores.

## How the network check works

Each random network mixes pipe segments with fittings, reducers, orifices, fixed losses, control
valves in every mode, pumps on curves (alone, or up to three in parallel with check valves),
splits, loops, closed lines, stopped pumps, two different fluids, tank ends and points in a pipe.
The page and the second solver work it out separately, and every flow and every pressure is
compared. The second solver treats closed lines in a different way: it keeps them in as lines with
an extremely high resistance, while the page removes them.

## Limits

These checks show that the page solves its equations correctly. They do not show that the equations
suit your system. Fitting K values, for example, carry an uncertainty of about 10 to 35 %.
Check results independently before you use them in design.
