import numpy as np
import torch
from torch import nn
from torch.utils.data import DataLoader, TensorDataset

class Network(nn.Module):
    def __init__(self):
        super().__init__()
        self.lstm=nn.LSTM(1,64,num_layers=2,batch_first=True,dropout=.15)
        self.head=nn.Linear(64,1)
    def forward(self,x):
        return self.head(self.lstm(x)[0][:,-1]).squeeze(-1)

class LSTMForecaster:
    def __init__(self,epochs=15,window=28):
        self.epochs=epochs
        self.window=window
    def fit_history(self,history):
        torch.manual_seed(42)
        self.scale=max(1.,float(history.units.mean()))
        x=[];y=[]
        for _,g in history.groupby("series_id"):
            values=g.sort_values("date").units.to_numpy(dtype=np.float32)/self.scale
            windows=np.lib.stride_tricks.sliding_window_view(values,self.window+1) if len(values)>self.window else []
            for row in windows:
                x.append(row[:-1]);y.append(row[-1])
        if not x: raise ValueError("Insufficient LSTM sequences")
        device="cuda" if torch.cuda.is_available() else "cpu"
        self.network=Network().to(device)
        loader=DataLoader(TensorDataset(torch.tensor(np.asarray(x)).unsqueeze(-1),torch.tensor(np.asarray(y))),batch_size=256,shuffle=True)
        optimizer=torch.optim.AdamW(self.network.parameters(),lr=.001)
        loss_fn=nn.SmoothL1Loss()
        for epoch in range(self.epochs):
            self.network.train()
            total=0.
            for inputs,targets in loader:
                optimizer.zero_grad()
                loss=loss_fn(self.network(inputs.to(device)),targets.to(device))
                loss.backward()
                nn.utils.clip_grad_norm_(self.network.parameters(),1.)
                optimizer.step()
                total+=loss.item()
            print(f"LSTM epoch {epoch+1}/{self.epochs}: {total/len(loader):.5f}",flush=True)
        self.network.cpu().eval()
        return self
    def predict_history(self,history,series_ids):
        groups={k:g.sort_values("date").units.to_numpy(dtype=np.float32) for k,g in history.groupby("series_id")}
        x=np.stack([groups[k][-self.window:] for k in series_ids])/self.scale
        with torch.inference_mode():
            return self.network(torch.tensor(x).unsqueeze(-1)).numpy()*self.scale
