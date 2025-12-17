#!/usr/bin/env python3
# ******************************************************************************
# shape_river_corridors.py
# ******************************************************************************

# Purpose:
# Plot active riverbed shapes anywhere
# Author:
# Arnaud Cerbelaud, 2025

# ******************************************************************************
# Import Python modules
# ******************************************************************************
import sys
import pandas as pd
import matplotlib.pyplot as plt
import numpy as np
from itertools import chain
import geopandas as gpd
import glob

# ******************************************************************************
# Declaration of variables (given as command line arguments)
# ******************************************************************************
# 1 - EIV_fits
# 2 - sword_files_in

# ******************************************************************************
# Get command line arguments
# ******************************************************************************
IS_arg = len(sys.argv)
if IS_arg != 3:
    print('ERROR - 2 argument must be used')
    raise SystemExit(22)

EIV_fits = sys.argv[1]
sword_files_in = sys.argv[2]

# ******************************************************************************
# Check if inputs exist
# ******************************************************************************
try:
    with open(EIV_fits) as file:
        pass
except IOError:
    print('ERROR - Unable to open ' + EIV_fits)
    raise SystemExit(22)

try:
    with open(sword_files_in) as file:
        pass
except IOError:
    print('ERROR - Unable to open ' + sword_files_in)
    raise SystemExit(22)

# ******************************************************************************
# Functions and variables
# ******************************************************************************

def get_color(i):
    colors = [
        "#66c2a5",  # soft green
        "#fc8d62",  # soft orange
        "#8da0cb",  # soft blue
        "#e78ac3",  # soft pink
        "#a6d854",  # light green
        "#ffd92f",  # yellow
        "#e5c494",  # tan
        "#b3b3b3",  # gray
        "#a6761d",  # brown
        "#666666",  # dark gray
        "#1b9e77",  # teal
        "#d95f02",  # rich orange
        "#7570b3",  # purple
        "#e7298a",  # magenta
        "#66a61e",  # green
        "#e6ab02",  # mustard
        "#a6761d",  # brown (again for grouping, change if needed)
        "#666666",  # dark gray (again for grouping, change if needed)
        "#ffd700",  # gold
        "#40e0d0"   # turquoise
    ]
    return colors[i]

# Define the 13 largest river systems to plot (basin code + name)
region  = [62,31,45,61,13,43,32,44,14,74,28,81,17]
region_order = {r: i for i, r in enumerate(region)}
names = ['Amazon', 'Ob', 'Ganges-Brahmaputra-Indus', 'Orinoco', 'Congo',
         'Yangtze-Yellow-Pearl', 'Yenisei', 'Mekong-Salween-Irrawaddy',
         'Niger', 'Mississippi', 'Volga', 'Alaska (Yukon)', 'Nile'] 
# Look for specific river name in SWORD attributes
biggest_rivers = ['Amazon river', 'Ob River', 'Ganga', 'Orinoco', 'Congo',
                 'Yangtze', 'Yenisei River', 'Mekong River', 'Niger River',
                 'Mississippi River', 'Volga', 'Yukon River', 'Nile River']

# ******************************************************************************
# Read files
# ******************************************************************************
print('Reading files')

# Read EIV_fits files
eiv_fits_files = sorted(
    (f for f in glob.iglob(EIV_fits + '*.csv')
     if any(f"_{r}_" in f for r in region)),
    key=lambda f: region_order[next(r for r in region if f"_{r}_" in f)]
)
eiv_fits_all = [pd.read_csv(x) for x in eiv_fits_files]

# Read sword files
sword_files = sorted(
    (f for f in glob.iglob(sword_files_in + '*.shp')
     if any(f"hb{r}_" in f for r in region)),
    key=lambda f: region_order[next(r for r in region if f"hb{r}_" in f)]
)
sword_all = [gpd.read_file(x) for x in sword_files]

# ******************************************************************************
# Adding river_name from SWORD and computing widths breaks
# ******************************************************************************
print("Adding river_name from SWORD")
# Adding river_name from SWORD
for j in range(len(region)):
    sword_all[j] = sword_all[j].drop(columns='geometry')
    eiv_fits_all[j] = eiv_fits_all[j].merge(sword_all[j][['reach_id', 'river_name']],
                                            on='reach_id',
                                            how='left'
                                            )

print("Computing widths breaks")
# Computing the widths breaks from the height breaks and hypsometric regression coefficients
for j in range(len(region)):
    eiv_fits_all[j]["w_break_0"] = eiv_fits_all[j]["y0_1"] + eiv_fits_all[j]["m_1"] * eiv_fits_all[j]["h_break_0"]
    eiv_fits_all[j]["w_break_1"] = eiv_fits_all[j]["y0_1"] + eiv_fits_all[j]["m_1"] * eiv_fits_all[j]["h_break_1"]
    eiv_fits_all[j]["w_break_2"] = eiv_fits_all[j]["y0_2"] + eiv_fits_all[j]["m_2"] * eiv_fits_all[j]["h_break_2"]
    eiv_fits_all[j]["w_break_3"] = eiv_fits_all[j]["y0_3"] + eiv_fits_all[j]["m_3"] * eiv_fits_all[j]["h_break_3"]
    

# ******************************************************************************
# Plot active riverbed shapes seen by SWOT (hypsometry via FLaPE-Byrd)
# ******************************************************************************
print('Creating plots')

# Loop through basins/rivers
fig, ax = plt.subplots(5, 3, figsize=(10, 10))
for j in range(len(region)):
    eiv_fits = eiv_fits_all[j][(eiv_fits_all[j]["river_name"]==biggest_rivers[j])]
    color = get_color(j)
    
    # Define active riverbed statistics from h and w breaks (with heights above the lowest observed)
    hn_cols_50 = np.array([0,
                           np.nanpercentile(eiv_fits["h_break_1"]-eiv_fits["h_break_0"],50),
                           np.nanpercentile(eiv_fits["h_break_2"]-eiv_fits["h_break_0"],50),
                           np.nanpercentile(eiv_fits["h_break_3"]-eiv_fits["h_break_0"],50)
                          ])
    wn_cols_50 = np.array([np.nanpercentile(eiv_fits["w_break_0"],50),
                           np.nanpercentile(eiv_fits["w_break_1"],50),
                           np.nanpercentile(eiv_fits["w_break_2"],50),
                           np.nanpercentile(eiv_fits["w_break_3"],50)
                          ])
    hn_cols_avg = np.array([0,
                            np.nanmean(eiv_fits["h_break_1"]-eiv_fits["h_break_0"]),
                            np.nanmean(eiv_fits["h_break_2"]-eiv_fits["h_break_0"]),
                            np.nanmean(eiv_fits["h_break_3"]-eiv_fits["h_break_0"])
                           ])
    wn_cols_avg = np.array([np.nanmean(eiv_fits["w_break_0"]),
                            np.nanmean(eiv_fits["w_break_1"]),
                            np.nanmean(eiv_fits["w_break_2"]),
                            np.nanmean(eiv_fits["w_break_3"])
                           ])
    
    wn_cols_min = np.array([np.nanpercentile(eiv_fits["w_break_0"],25), np.nanpercentile(eiv_fits["w_break_1"],25), np.nanpercentile(eiv_fits["w_break_2"],25), np.nanpercentile(eiv_fits["w_break_3"],25)])
    wn_cols_max = np.array([np.nanpercentile(eiv_fits["w_break_0"],75),np.nanpercentile(eiv_fits["w_break_1"],75),np.nanpercentile(eiv_fits["w_break_2"],75),np.nanpercentile(eiv_fits["w_break_3"],75)])
    
        
    # X Width Y height graphs, with 25th-75th interquartile range
    ax[j//3, j%3].plot(wn_cols_avg/2, hn_cols_avg,
                       linestyle='-', color = color, linewidth=2, label = "Mean")
    ax[j//3, j%3].plot(- wn_cols_avg/2, hn_cols_avg,
                       linestyle='-', color = color, linewidth=2)
    ax[j//3, j%3].plot(wn_cols_50/2, hn_cols_50,
                       linestyle='--', color = color, linewidth=2, label = "Median")
    ax[j//3, j%3].plot(- wn_cols_50/2, hn_cols_50,
                       linestyle='--', color = color, linewidth=2)
    ax[j//3, j%3].fill_betweenx(hn_cols_50 + np.array([0,0,0,np.nanpercentile(eiv_fits["h_break_3"]-eiv_fits["h_break_0"],75)-np.nanpercentile(eiv_fits["h_break_3"]-eiv_fits["h_break_0"],50)]),
                                wn_cols_min/2, wn_cols_max/2,
                                linestyle='-', color = color, alpha = 0.3, linewidth=1.5, label = "Interquartile range")
    ax[j//3, j%3].fill_betweenx(hn_cols_50 + np.array([0,0,0,np.nanpercentile(eiv_fits["h_break_3"]-eiv_fits["h_break_0"],75)-np.nanpercentile(eiv_fits["h_break_3"]-eiv_fits["h_break_0"],50)]),
                                - wn_cols_min/2, - wn_cols_max/2,
                                linestyle='-', color = color, alpha = 0.3, linewidth=1.5)
    
    ax[j//3, j%3].tick_params(axis='both', which='major', labelsize=8)
    ax[j//3, j%3].set_xlim(-2000,2000)
    ax[j//3, j%3].set_ylim(0,15)
    ax[j//3, j%3].set_title(biggest_rivers[j] + ": " + str(len(eiv_fits)) + " reaches", fontsize=10)
    ax[j//3, j%3].set_xlabel('Width (m)',fontsize=9)
    ax[j//3, j%3].set_ylabel('Height (m)',fontsize=9)

plt.tight_layout()
plt.show()