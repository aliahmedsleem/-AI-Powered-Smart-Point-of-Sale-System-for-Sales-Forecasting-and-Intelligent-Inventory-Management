"""V2 regressors sharing causal feature inputs."""
import numpy as np
from xgboost import XGBRegressor

def build_xgboost(device="cuda"):
    if device not in ("cuda","cpu"):
        raise ValueError("Unsupported device")
    return XGBRegressor(n_estimators=350,max_depth=7,learning_rate=.05,
        subsample=.85,colsample_bytree=.85,tree_method="hist",device=device,
        objective="reg:squarederror",random_state=42,n_jobs=4)

class MultivariateLSTM:
    """Recurrent model over ordered demand lags and a contextual feature branch."""
    def __init__(self,epochs=15,batch_size=512,device="auto"):
        self.epochs=epochs
        self.batch_size=batch_size
        self.device=device

    def fit(self,X,y):
        import torch
        from torch.utils.data import DataLoader,TensorDataset
        from network_v2 import DemandNetwork
        from features_v2 import FEATURES,LAGS
        torch.manual_seed(42)
        device=("cuda" if torch.cuda.is_available() else "cpu") if self.device=="auto" else self.device
        a=X[FEATURES].to_numpy(dtype=np.float32)
        target=np.asarray(y,dtype=np.float32)
        self.mean=a.mean(axis=0)
        self.scale=np.maximum(a.std(axis=0),1e-5)
        self.target_scale=max(float(target.mean()),1.)
        self.lag_indices=[FEATURES.index(f"lag_{n}") for n in reversed(LAGS)]
        a=(a-self.mean)/self.scale
        self.network=DemandNetwork(len(FEATURES),self.lag_indices).to(device)
        loader=DataLoader(TensorDataset(torch.from_numpy(a),torch.from_numpy(target/self.target_scale)),
                          batch_size=self.batch_size,shuffle=True)
        opt=torch.optim.AdamW(self.network.parameters(),lr=.001)
        loss_fn=torch.nn.SmoothL1Loss()
        for epoch in range(self.epochs):
            self.network.train()
            total=0.
            for features,labels in loader:
                features,labels=features.to(device),labels.to(device)
                opt.zero_grad()
                loss=loss_fn(self.network(features),labels)
                loss.backward()
                torch.nn.utils.clip_grad_norm_(self.network.parameters(),1.)
                opt.step()
                total+=loss.item()*len(labels)
            print(f"V2 LSTM epoch {epoch+1}/{self.epochs}: {total/len(target):.5f}",flush=True)
        self.network.cpu().eval()
        return self

    def predict(self,X):
        import torch
        from features_v2 import FEATURES
        a=(X[FEATURES].to_numpy(dtype=np.float32)-self.mean)/self.scale
        with torch.inference_mode():
            chunks=[self.network(torch.from_numpy(a[i:i+4096])).numpy() for i in range(0,len(a),4096)]
        return np.maximum(0,np.concatenate(chunks)*self.target_scale) if chunks else np.empty(0)
