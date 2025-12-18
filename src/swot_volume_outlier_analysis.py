#!/usr/bin/env python3
# ******************************************************************************
# swot_volume_outlier_analysis.py
# ******************************************************************************

# Purpose:
# Identify outliers in the SWOT-derived river storage anomaly magnitudes,
# with respect to the associated drained area.
# Author:
# Arnaud Cerbelaud, 2025

# ******************************************************************************
# Import Python modules
# ******************************************************************************
import pandas as pd
import xarray as xr
import numpy as np
import glob
from datetime import datetime, timedelta
import os
import sys
import geopandas as gpd
import matplotlib.pyplot as plt
import seaborn as sns
import statsmodels.api as sm


# ******************************************************************************
# Declaration of variables (given as command line arguments)
# ******************************************************************************
# 1 - RSA_in
# 2 - mb_in
# 3 - ms_in
# 4 - RSA_outliers_out

# ******************************************************************************
# Get command line arguments
# ******************************************************************************
IS_arg = len(sys.argv)
if IS_arg != 5:
    print('ERROR - 4 arguments must be used')
    raise SystemExit(22)

RSA_in = sys.argv[1]
mb_in = sys.argv[2]
ms_in = sys.argv[3]
RSA_outliers_out = sys.argv[4]

# ******************************************************************************
# Check if inputs exist
# ******************************************************************************
try:
    with open(RSA_in) as file:
        pass
except IOError:
    print('ERROR - Unable to open ' + RSA_in)
    raise SystemExit(22)

try:
    with open(mb_in) as file:
        pass
except IOError:
    print('ERROR - Unable to open ' + mb_in)
    raise SystemExit(22)

try:
    with open(ms_in) as file:
        pass
except IOError:
    print('ERROR - Unable to open ' + ms_in)
    raise SystemExit(22)

# ******************************************************************************
# Read files
# ******************************************************************************
print('Reading files')
# ------------------------------------------------------------------------------
# SWOT-derived Volume Anomalies Ranges (Delta_RSA)
# ------------------------------------------------------------------------------
# List regional SWOT-based Delta_RSA shapefiles
SWOT_reach_anom_files = sorted(list(glob.iglob(RSA_in + '*.shp')))
# Retrieve pfaf numbers from file
pfaf_list = pd.Series([x.partition("pfaf_")[-1][0:2]
                          for x in SWOT_reach_anom_files]).sort_values()
pfaf_list_int = [int(x) for x in pfaf_list]  # convert all elements to int
pfaf_list_int.append(54) # adds missing basin 54
# Sort files by pfaf to align with SWOT observed files
SWOT_reach_anom_files = pd.Series(SWOT_reach_anom_files)[pfaf_list.index.values].tolist()
pfaf_list_int.sort()

# Read SWOT Delta_RSA shapefiles
SWOT_reach_anom_all = [gpd.read_file(x).set_index('reach_id') for x in SWOT_reach_anom_files]
# Add placeholder file at pfaf 54 for missing file
SWOT_reach_anom_all.insert(35, [])
SWOT_reach_anom_files.insert(35, [])

# ------------------------------------------------------------------------------
# Load MERIT-Basins shapefiles from associated regions
# ------------------------------------------------------------------------------
# Load relevant MERIT-Basins shapefiles
mb_files = sorted(list(glob.iglob(mb_in + '*.shp')))
# Read MERIT-Basins shapefiles
mb_shps = [gpd.read_file(x, columns = ['COMID', 'uparea', 'meanQ']) for x in mb_files]
    
# ------------------------------------------------------------------------------
# MERIT-SWORD
# ------------------------------------------------------------------------------
# Read SWORD to MB translation
ms_df_files = sorted(list(glob.iglob(ms_in + '*.nc')))
ms_df_all   = [xr.open_dataset(x).to_dataframe() for x in ms_df_files]


# ******************************************************************************
# Merge drained area from Merit-SWORD to the SWOT Delta_RSA database
# ******************************************************************************
# Loop through regions
for j in range(len(SWOT_reach_anom_files)):
    try:
        V_anom = SWOT_reach_anom_all[j]
        ms_df  = ms_df_all[j]
        mb     = mb_shps[j]
        
        # Retrieve reaches corresponding to volume observations
        ms_swot = ms_df.loc[ms_df.index.isin(V_anom.index.values)].reset_index()
        # Merge ms_df with mb to attach uparea to each mb_1 (= COMID)
        merged = ms_swot.merge(mb[['COMID', 'uparea', 'meanQ']], left_on='mb_1', right_on='COMID', how='left')
        # Merge that with V_anom using sword <-> reach_id
        V_anom = V_anom.reset_index().merge(merged[['sword', 'mb_1', 'uparea', 'meanQ']], left_on='reach_id', right_on='sword', how='left')
        # Tidy up
        V_anom = V_anom.drop(columns='sword').set_index('reach_id')
        
        SWOT_reach_anom_all[j] = V_anom
    except:
        print(f"An unexpected error occurred: Skipping...")
        continue


# ******************************************************************************
# Perform outlier analysis of the derived river storage variability estimates
# from SWOT based on the expected increasing relationship between the range in
# cross-sectional area change delta_A = delta_RSA/L (we normalize by the varying
# length of each SWORD reach L to control for scaling) and the corresponding
# upstream drained area (facc)
# ******************************************************************************

# Prepare empty lists to collect summary stats
summary_list_facc    = []
summary_list_dist_out = []
vol_nonoutliers = []
vol_outliers = []
sea_nonoutliers = []
sea_outliers = []
sea_all = []

# Start plotting
sns.set_theme(style="whitegrid", context="talk")
# Choose explanatory factor (X variable) for the regression-based outlier detection
var_drainedarea = 'uparea'   # ('uparea' from ms translation or 'facc' directly from SWORD)

# Loop through files=basins
for i, gdf in enumerate(SWOT_reach_anom_all):
    
    # Recalculating cross-sectional area change range (Y variable) for the
    # regression-based outlier detection
    try:
        gdf['area_amp'] = gdf['vol_amp']/gdf['reach_len']*1000
        gdf = gdf.dropna(subset=[var_drainedarea, 'area_amp']).copy()
    except:
        continue
    
    # --- Define 6 drained area quantile bins for coloring and stats ---
    gdf['acc_bin'] = pd.qcut(gdf[var_drainedarea], q=6, duplicates='drop')
    intervals = gdf['acc_bin'].cat.categories
    bin_midpoints = [(iv.left + iv.right) / 2 for iv in intervals]
    labels = [f"{int(round(iv.left))}–{int(round(iv.right))}" for iv in intervals]
    gdf['acc_bin'].cat.rename_categories(labels)
    ###########
    # --- Also define 6 dist_out quantile bins for stats ---
    gdf['dist_out_bin'] = pd.qcut(gdf['dist_out']/1000, q=6, duplicates='drop')
    intervals = gdf['dist_out_bin'].cat.categories
    bin_midpoints = [(iv.left + iv.right) / 2 for iv in intervals]
    labels = [f"{int(round(iv.left))}–{int(round(iv.right))}" for iv in intervals]
    gdf['dist_out_bin'].cat.rename_categories(labels)
    ###########
    
    # --- Log-transform for regression ---
    gdf['log_acc'] = np.log10(gdf[var_drainedarea])
    gdf['log_area_amp'] = np.log10(gdf['area_amp'])
    
    # --- Fit robust linear regression (log-log relationship) ---
    X = sm.add_constant(gdf['log_acc'])
    model = sm.RLM(gdf['log_area_amp'], X, M=sm.robust.norms.HuberT())
    results = model.fit()
    
    # Predicted values and residuals
    gdf['pred_log_area_amp'] = results.predict(X)
    gdf['residual'] = gdf['log_area_amp'] - gdf['pred_log_area_amp']
    
    # --- Heteroscedastic outlier threshold ---
    sigma = gdf['residual'].std()
    f_median = gdf[var_drainedarea].median()
    alpha = 0.1  # growth rate of allowed residual
    k = 2.5  # number of "std" units
    
    gdf['threshold'] = k * sigma * (gdf[var_drainedarea] / f_median) ** alpha
    gdf['is_outlier'] = abs(gdf['residual']) > gdf['threshold']
    
    print(f"\nDataset {i+1} — Outliers detected: {gdf['is_outlier'].sum()} / {len(gdf)}")
    
    ############
    # --- Compute outlier statistics per drained area bin ---
    for bin_label, group in gdf.groupby('acc_bin'):
        n_total = len(group)
        n_outliers = group['is_outlier'].sum()
        ratio_outliers = n_outliers / n_total if n_total > 0 else 0
        
        # Store stats in dict
        summary_list_facc.append({
            'iteration': pfaf_list_int[i],
            'acc_bin': bin_label,
            'n_total': n_total,
            'n_outliers': n_outliers,
            'ratio_outliers': ratio_outliers
        })
    ############
    # --- Compute outlier statistics per dist_out bin ---
    for bin_label, group in gdf.groupby('dist_out_bin'):
        n_total = len(group)
        n_outliers = group['is_outlier'].sum()
        ratio_outliers = n_outliers / n_total if n_total > 0 else 0
        
        # Store stats in dict
        summary_list_dist_out.append({
            'iteration': pfaf_list_int[i],
            'dist_out_bin': bin_label,
            'n_total': n_total,
            'n_outliers': n_outliers,
            'ratio_outliers': ratio_outliers
        })
    
    ###########
    # --- Compute vol_amp = delta_RSA and seasonality of outliers
    vol_nonoutliers.append( np.sum(gdf['vol_amp'][gdf['is_outlier']==0]) )
    vol_outliers.append(    np.sum(gdf['vol_amp'][gdf['is_outlier']==1]) )
    sea_nonoutliers.append( np.mean(gdf['vol_seas'][gdf['is_outlier']==0]) )
    sea_outliers.append(    np.mean(gdf['vol_seas'][gdf['is_outlier']==1]) )
    sea_all.append(         np.mean(gdf['vol_seas']) )
    ###########
    
    # --- AREA_AMP - FACC Scatterplot ---
    plt.figure(figsize=(10, 6))
    
    # Non-outliers
    sns.scatterplot(
        data=gdf.loc[~gdf['is_outlier']],
        x=var_drainedarea,
        y='area_amp',
        hue='acc_bin',
        palette='viridis',
        alpha=0.7,
        s=40,
        edgecolor=None
    )
    
    # Outliers (red Xs)
    sns.scatterplot(
        data=gdf.loc[gdf['is_outlier']],
        x=var_drainedarea,
        y='area_amp',
        color='red',
        marker='x',
        s=60,
        label='Outliers'
    )
    
    # Regression line (in log–log space, back-transformed)
    facc_range = np.logspace(np.log10(gdf[var_drainedarea].min()), np.log10(gdf[var_drainedarea].max()), 200)
    pred = results.predict(sm.add_constant(np.log10(facc_range)))
    plt.plot(facc_range, 10**pred, color='black', linewidth=2, label='Regression fit')
    
    # --- Log scale for x-axis and y-axis ---
    plt.xscale('log')
    plt.yscale('log')
    plt.ylim()
    
    plt.title("Pfaf " + str(pfaf_list_int[i]) + " (regression-based outliers)")
    plt.xlabel("Flow accumulation, $km^2$")
    plt.ylabel("Cross-sectional Area Change Range, $km^2$")
    plt.legend(title="Flow accumulation bins")
    plt.tight_layout()
    plt.show()
    
    plt.figure(figsize=(10, 6))
    
    ########## FACC - DIST_OUT scatterplot
    # Plot all points (non-outliers + outliers) in default color
    sns.scatterplot(
        data=gdf[gdf['is_outlier']==False],
        x=var_drainedarea,
        y='dist_out',
        color='blue',
        alpha=0.6,
        s=40,
    )
    
    # Overlay outliers as red crosses
    sns.scatterplot(
        data=gdf[gdf['is_outlier']],
        x=var_drainedarea,
        y='dist_out',
        color='red',
        marker='x',
        s=60,
        label='Outliers'
    )
    
    plt.xscale('log')  # optional if facc spans orders of magnitude
    plt.xlabel("Flow accumulation, $km^2$")
    plt.ylabel("Distance from outlet, m")
    plt.legend()
    plt.tight_layout()
    plt.show()
    
    ### Write to new shapefiles
    fp_out = RSA_outliers_out + 'SWORD_obs_anom_pfaf_' + str(pfaf_list_int[i]) + '_outliers.shp'
    gdf.drop(columns=['acc_bin','dist_out_bin'], inplace=True)
    gdf.to_file(fp_out)

# ******************************************************************************
# Print out results from outlier detection
# ******************************************************************************

print("DeltaRSA proportion in outliers")
sum(vol_outliers)/(sum(vol_outliers)+sum(vol_nonoutliers))

print("RSA seasonality shift within outliers")
np.nanmean(np.array(sea_all)-np.array(sea_outliers))*30

# Convert to a DataFrame
outlier_summary_facc = pd.DataFrame(summary_list_facc)
outlier_summary_dist_out = pd.DataFrame(summary_list_dist_out)

# Show and save the summary
print(outlier_summary_facc)
print(outlier_summary_dist_out)
outlier_summary_facc.to_excel(RSA_outliers_out + 'summary_outliers_acc_new.xlsx')
outlier_summary_dist_out.to_excel(RSA_outliers_out + 'summary_outliers_dist_out_new.xlsx')