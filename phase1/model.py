import torch
from src.models.amazon_contrastive_tgat import HybridAmazonModel

class IndexedTGAT(HybridAmazonModel):
    """Batch implementation using upstream projections, rates, residuals and decoder."""
    def logits(self,x):
        enc=self.encoder
        embeddings=[]
        for side,own,other,query,key,value,rate in (
            (0,enc.user_emb,enc.prod_emb,enc.query_u,enc.key_p,enc.val_p,enc.raw_tau_user),
            (1,enc.prod_emb,enc.user_emb,enc.query_p,enc.key_u,enc.val_u,enc.raw_tau_prod)):
            root=own(x[:,side,0,:16])
            neighbors=other(x[:,side,1:,:16])
            age=x[:,side,1:,16]
            attention=(query(root)[:,None,:]*key(neighbors)).sum(-1)/(root.shape[-1]**0.5)
            attention=attention.masked_fill(age<0,-1e9).softmax(-1)
            weight=attention*(age>=0)*torch.exp(-enc.get_tau(rate)*age.clamp_min(0))
            embeddings.append(root+(weight[:,:,None]*value(neighbors)).sum(1))
        return (embeddings[0]*embeddings[1]).sum(-1)

def score(model,x):
    with torch.inference_mode():
        return torch.cat([torch.sigmoid(-model.logits(batch)) for batch in x.split(512)]).numpy()
