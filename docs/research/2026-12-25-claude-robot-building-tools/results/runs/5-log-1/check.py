import duckdb,numpy as np
j=duckdb.sql("select * from 'log/joint_states.parquet'").fetchnumpy();T=(j['t_ns']-j['t_ns'][0])/1e9
d=np.diff(T)
for n in('shoulder','elbow'):
    s=np.diff(j[n]); 
    for i in np.where(abs(s)>0.05)[0]: print(n,'step',round(T[i],2),'->',round(T[i+1],2),j[n][i].round(4),j[n][i+1].round(4),'vel',j[n+'_vel'][i].round(4),j[n+'_vel'][i+1].round(4))
ok=(d<.03)&(np.round(T[1:],2)%15>.001); fd=np.degrees(np.diff(j['shoulder'])/d)  # skip the hole and the 15 s resets
print('independent peak from positions',abs(fd[ok]).max(),T[:-1][ok][abs(fd[ok]).argmax()])
i=np.argmax(d); print('speeds at hole edges deg/s',np.degrees(j['shoulder_vel'][i:i+2]))
print('sorted',(np.diff(j['t_ns'])>0).all(),'expected rows',round((T[-1])/.02)+1,'per 15 s cycle',np.bincount((T//15).astype(int)))
for c in range(8):
    m=(T>=15*c-1e-4)&(T<15*(c+1)-1e-4); k=np.argmax(abs(j['shoulder_vel'])*m); print('cycle',c+1,'peak',round(np.degrees(abs(j['shoulder_vel'][k])),2),'at',round(T[k],2))
b=duckdb.sql("select * from 'log/battery.parquet'").fetchnumpy();v=b['volts']
# brute-force q3 on raw data, zeros included
for i in range(len(v)):
    if (v[i:i+11]<11.5).all(): print('brute q3',b['stamp'][i]-b['stamp'][0]);break
