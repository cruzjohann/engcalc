# Checks of the Line Hydraulics Builder

These scripts test the calculation code of the
[Line Hydraulics Builder](https://cruzjohann.github.io/engcalc/hydraulics/), version 1.2.
They read the code straight from `../index.html`, the page that is published, so they test what
you use in the browser.

| File | What it checks |
| --- | --- |
| `check_formulas.py` | Friction factor, Hooper 2K fittings, reducers and expanders, valve coefficient (also choked), water properties and the pump curve, against the `fluids` and `CoolProp` libraries. |
| `check_features.py` | Single features against hand calculations: high points, orifice limits against the published table, choked plates and valves, blocked-line pressure, pump curve from a table (against SciPy), pump speed, viscosity correction, efficiency and NPSH required along the curve, system curve, tank levels, tank and pipe-point pressures, mixing of two fluids, backward flow, stopped pumps and closed lines, and the refusal of bad inputs. |
| `check_networks.py` | Random networks against a second solver, flow by flow and pressure by pressure. |
| `check_balance.py` | The answers of the page, put into the equations of the second solver. This covers the networks that the second solver cannot solve by itself. |
| `independent_solver.py` | The second solver. It is written separately in Python with SciPy and shares no code with the page. |
| `check_ui.py` | The page itself in a browser: building, editing, cases, undo, groups, save and open, recent diagrams, two tabs, arranging, profile chart, curve table, size picker, units, report, random use, and a phone screen. |
| `run_app.js` | Runs the page's calculation code in Node for the scripts above. |

## Results

Full output: [`results.txt`](results.txt).

| Check | Result |
| --- | --- |
| Friction factor, fittings, reducers and expanders against `fluids` | Agree to better than 1 part in 10⁹ |
| Valve coefficient against `fluids`, 200 valves, 66 of them choked | Within 0.006 % (`fluids` uses rounded unit constants) |
| Water properties against CoolProp, 1 to 96 °C | Density 0.002 %, viscosity 0.05 %, vapour pressure 0.1 % |
| Orifice cavitation, damage and choking limits against NUREG/CR-6031, Table 6.4 | Within 0.011 for every value in the table that was checked |
| Pump curve from a table, against `PchipInterpolator` in SciPy | Agree to better than 1 part in 10⁹ |
| Single features against hand calculations | 70 of 70 pass, including 33 bad inputs refused |
| 1,000 random networks against the second solver | 964 compared: 10,434 flows within 0.0000005 m³/h, 20,868 pressures within 0.0003 kPa |
| Answers of the page in the equations of the second solver, 4,000 networks | 3,889 answers, 100,379 equations: all balance within 0.000003 (kPa or m³/h) |
| The page in a browser | 82 of 82 pass, including 700 random actions |

Of the 36 networks not compared, the page refused 26: the setpoint could not be met or the line needed no
pump, and the second solver found no physical answer either. It marked 1 as having no single steady answer,
because two different fluids meet there and the direction of flow depends on which one fills the line.
The second solver did not converge on the other 9. Those are covered by `check_balance.py`.

## Running

```
pip install numpy scipy fluids CoolProp playwright
python3 check_formulas.py
python3 check_features.py
python3 check_networks.py 1000 21
python3 check_balance.py 1000 21
python3 check_balance.py 3000 77
python3 check_ui.py
```

You also need Node, and for `check_ui.py` a browser (`playwright install chromium`).
`check_networks.py` takes the number of networks and a seed; 1000 networks take about 30 minutes
on two processor cores.

## How the network check works

Each random network mixes pipe segments with fittings, reducers, orifices, fixed losses, control
valves in every mode, pumps on curves (alone, or up to three in parallel with check valves),
splits, loops, closed lines, stopped pumps, two different fluids, tank ends with and without a liquid
level, and points in a pipe. Pump curves come from three points or from a table, some pumps have the
viscosity correction, and some have a speed that must be found. Some orifice plates are choked.
The page and the second solver work it out separately, and every flow and every pressure is
compared. The second solver treats closed lines in a different way: it keeps them in as lines with
an extremely high resistance, while the page removes them.

## Limits

These checks show that the page solves its equations correctly. They do not show that the equations
suit your system. Fitting K values, for example, carry an uncertainty of about 10 to 35 %.
Check results independently before you use them in design.
