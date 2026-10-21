import numpy as np, pandas as pd

d = pd.read_csv("fluxdata_p385.csv").sort_values("angle")
ang  = d["angle"].to_numpy()
flux = d["flux"].to_numpy()

dtheta = 2.0                                   # bin width in degrees
edges   = np.arange(0, 180 + dtheta, dtheta)   # 0..180
centers = 0.5 * (edges[:-1] + edges[1:])

f = np.interp(centers, ang, flux)              # flux at bin centres
w = f * np.sin(np.radians(centers))            # sin(theta) factor (see below)

with open("p385_theta.mac", "w") as out:
    out.write("/gps/ang/type user\n")
    out.write("/gps/hist/type theta\n")
    out.write("/gps/hist/reset\n")
    for upper, wi in zip(edges[1:], w):
        out.write(f"/gps/hist/point {np.radians(upper):.6f} {wi:.6f}\n")