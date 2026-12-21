import numpy as np, pandas as pd

"""
Convert flux data from CSV to a Geant4 macro file for use with the General Particle Source (GPS).
This script reads flux data from a CSV file, interpolates the flux values at specified bin centers, 
and writes the corresponding GPS macro commands to a .mac file.
"""

model = "MP320"  # Models "p385" or "MP320" 
angle_shift = 0.0
if model == "MP320":
    # shift angles by 90 degrees to match NOvA
    angle_shift = 90.0

d = pd.read_csv(f"fluxdata_{model}.csv").sort_values("angle")
ang = (d["angle"].to_numpy() - angle_shift) % 360.0 # shift angles and wrap around 360 degrees
flux = d["flux"].to_numpy()

order = np.argsort(ang)
ang = ang[order]
flux = flux[order]

dtheta = 1.0                                   # bin width in degrees
edges   = np.arange(0, 180 + dtheta, dtheta)   
centers = 0.5 * (edges[:-1] + edges[1:])

f = np.interp(centers, ang, flux)              # flux at bin centres
w = f * np.sin(np.radians(centers))            # sin(theta) factor (see below)

with open(f"{model}_theta.mac", "w") as out:
    out.write("/gps/ang/type user\n")
    out.write("/gps/ang/surfnorm false\n")
    out.write("# Set rotation so theta=0 is xy plane\n")
    out.write("/gps/ang/rot1 0 1 0\n")
    out.write("/gps/ang/rot2 0 0 1\n")
    out.write("/gps/hist/reset\n")
    out.write("/gps/hist/type theta\n")
    out.write("# Data from Remetti et al 2017\n")
    out.write(f"# using convert_flux.py with Fluxdata_{model}.csv\n")
    out.write("/gps/hist/point 0.000000 0\n") 
    for upper, wi in zip(edges[1:], w):
        out.write(f"/gps/hist/point {np.radians(upper):.6f} {wi:.6f}\n")