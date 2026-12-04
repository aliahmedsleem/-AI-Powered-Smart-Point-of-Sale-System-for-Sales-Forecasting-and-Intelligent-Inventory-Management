import torch
from torch import nn

class DemandNetwork(nn.Module):
    def __init__(self,feature_count,lag_indices):
        super().__init__()
        self.register_buffer("lag_indices",torch.tensor(lag_indices,dtype=torch.long))
        self.recurrent=nn.LSTM(1,64,num_layers=2,batch_first=True,dropout=.15)
        self.context=nn.Sequential(nn.Linear(feature_count,64),nn.ReLU(),nn.Dropout(.1))
        self.head=nn.Sequential(nn.Linear(128,64),nn.ReLU(),nn.Linear(64,1),nn.Softplus())

    def forward(self,x):
        lag=x.index_select(1,self.lag_indices).unsqueeze(-1)
        _,(hidden,_)=self.recurrent(lag)
        return self.head(torch.cat([hidden[-1],self.context(x)],dim=1)).squeeze(-1)
