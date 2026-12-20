import copy
import random
import time
import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

def set_seed(seed: int = 42) -> None:
    random.seed(seed)
    np.random.seed(seed)
    torch.manual_seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)

class FlowAutoencoder(nn.Module):
    def __init__(self, input_dim: int, hidden_dim: int = 16, latent_dim: int = 4) -> None:
        super().__init__()
        self.encoder = nn.Sequential(
            nn.Linear(input_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, latent_dim),
            nn.ReLU(),
        )
        self.decoder = nn.Sequential(
            nn.Linear(latent_dim, hidden_dim),
            nn.ReLU(),
            nn.Linear(hidden_dim, input_dim),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        z = self.encoder(x)
        return self.decoder(z)

def train_autoencoder(
    X_normal_train: np.ndarray,
    X_normal_val: np.ndarray,
    epochs: int = 40,
    batch_size: int = 64,
    lr: float = 1e-3,
    patience: int = 6,
    seed: int = 42,
) -> tuple[FlowAutoencoder, float, float]:
    set_seed(seed)
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    model = FlowAutoencoder(input_dim=X_normal_train.shape[1]).to(device)
    optimizer = torch.optim.Adam(model.parameters(), lr=lr)
    criterion = nn.MSELoss()

    train_ds = TensorDataset(torch.tensor(X_normal_train, dtype=torch.float32))
    train_loader = DataLoader(train_ds, batch_size=min(batch_size, max(1, len(train_ds))), shuffle=True)
    val_tensor = torch.tensor(X_normal_val, dtype=torch.float32, device=device)

    best_loss = float('inf')
    best_state = copy.deepcopy(model.state_dict())
    stale_epochs = 0

    start_t = time.perf_counter()
    for _ in range(epochs):
        model.train()
        for (batch_x,) in train_loader:
            batch_x = batch_x.to(device)
            optimizer.zero_grad()
            recon = model(batch_x)
            loss = criterion(recon, batch_x)
            loss.backward()
            optimizer.step()

        model.eval()
        with torch.no_grad():
            val_recon = model(val_tensor)
            val_loss = float(criterion(val_recon, val_tensor).item())

        if val_loss < best_loss - 1e-6:
            best_loss = val_loss
            best_state = copy.deepcopy(model.state_dict())
            stale_epochs = 0
        else:
            stale_epochs += 1
            if stale_epochs >= patience:
                break

    train_seconds = time.perf_counter() - start_t
    model.load_state_dict(best_state)
    model.eval()
    val_errors = score_autoencoder(model, X_normal_val, device=device)
    val_threshold = float(np.quantile(val_errors, 0.95)) if len(val_errors) > 0 else 0.0
    return model, val_threshold, train_seconds

def score_autoencoder(model: FlowAutoencoder, X: np.ndarray, device: torch.device | None = None) -> np.ndarray:
    if len(X) == 0:
        return np.array([], dtype=float)
    dev = device or torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    model.eval()
    with torch.no_grad():
        x_t = torch.tensor(X, dtype=torch.float32, device=dev)
        recon = model(x_t)
        mse = torch.mean((x_t - recon) ** 2, dim=1)
    return mse.cpu().numpy().astype(float)
