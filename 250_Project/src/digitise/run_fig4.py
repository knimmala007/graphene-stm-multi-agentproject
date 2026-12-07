import numpy as np, json, sys
import os
ROOT=os.path.abspath(os.path.join(os.path.dirname(__file__),'..','..'))
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
from digitise import digitise
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from PIL import Image
P=os.path.join(ROOT,'data','raw_figures','fig4_single_dopant_spectra.png')
cfg={
 'fig4c':dict(frame=dict(L=110,R=546,B=1133,T=648), xvals=np.arange(2.0,7.01,0.5), yvals=np.round(np.arange(0,1.61,0.2),2),
              exclude=[(122,225,655,730)], ylab='Z_nm'),
 'fig4d':dict(frame=dict(L=731,R=1167,B=1131,T=646), xvals=np.arange(2.5,7.01,0.5), yvals=np.arange(-0.5,3.51,0.5),
              exclude=[(1060,1160,655,725)], ylab='dZdV_nm_per_V',apex=True),
}
import os; pass
img=np.asarray(Image.open(P).convert('RGB'))
for name,c in cfg.items():
    out,rep,(px,py)=digitise(P,c['frame'],c['xvals'],c['yvals'],c['exclude'],apex=c.get('apex',False))
    print(name,'calibration: x resid max %.2f px, y resid max %.2f px; %.1f px/V, %.1f px/unit'%(rep['x_resid_max_px'],rep['y_resid_max_px'],rep['x_px_per_unit'],rep['y_px_per_unit']))
    grid=np.round(np.arange(c['xvals'][0],7.0001,0.01),2)
    cols={}
    for k,lab in (('black','A'),('red','B')):
        d=out[k]; o=np.argsort(d['x']); x=d['x'][o]; y=d['y'][o]
        print(' ',lab,'points',len(x),'V range %.3f..%.3f'%(x.min(),x.max()),'apex columns fixed',d['apex_columns_fixed'],'half-thickness px %.2f'%d['half_thickness_px'])
        # gaps larger than 0.05 V are left empty, not bridged
        yy=np.interp(grid,x,y,left=np.nan,right=np.nan)
        gaps=np.diff(x); 
        for i in np.where(gaps>0.05)[0]:
            yy[(grid>x[i])&(grid<x[i+1])]=np.nan
        cols[lab]=yy
    arr=np.column_stack([grid,cols['A'],cols['B']])
    np.savetxt(os.path.join(ROOT,'data','digitised','spectra',f'{name}_A_B.csv'),arr,delimiter=',',header=f'V,{c["ylab"]}_A_black,{c["ylab"]}_B_red',comments='',fmt='%.5f')
    filled=[np.isnan(cols['A']),np.isnan(cols['B'])]
    clean=[]
    for j,lab in enumerate('AB'):
        y=cols[lab].copy(); ok=~np.isnan(y)
        # leave the last 0.03 V (inside the frame margin) as the nearest valid value, flagged
        y=np.interp(grid,grid[ok],y[ok]); clean.append(y)
    np.savetxt(os.path.join(ROOT,'data','digitised','spectra',f'{name}_A_B_filled.csv'),np.column_stack([grid,clean[0],clean[1],filled[0],filled[1]]),delimiter=',',
               header=f'V,{c["ylab"]}_A_black,{c["ylab"]}_B_red,A_was_interpolated,B_was_interpolated',comments='',fmt=['%.2f','%.5f','%.5f','%d','%d'])
    # overlay
    fr=c['frame']; fig,ax=plt.subplots(figsize=(10,9))
    ax.imshow(img,interpolation='nearest')
    for k,col in (('black','cyan'),('red','lime')):
        ax.plot(out[k]['px'],out[k]['py'],'.',ms=1.5,color=col)
    ax.set_xlim(fr['L']-40,fr['R']+20); ax.set_ylim(fr['B']+25,fr['T']-20)
    ax.set_title(f'{name} overlay (cyan=A extracted, lime=B extracted)'); fig.savefig(os.path.join(ROOT,'data','digitised','overlays',f'{name}_overlay.png'),dpi=130); plt.close(fig)
