"""Small CNN for static fist-letter hand crops (A, E, M, N, S, T).

torch.nn only (no torchvision). Input is [B, 3, 96, 96] float in [0, 1],
the chirality- and orientation-normalized crops from asl_hg_crops.npz.
96 -> 48 -> 24 -> 12 -> 6 after four pools.
"""
import torch.nn as nn


class HandCnn(nn.Module):
    def __init__(self, n_classes=6, ch=(24, 48, 96, 128)):
        super().__init__()
        layers = []
        c = 3
        for co in ch:
            layers += [nn.Conv2d(c, co, 3, padding=1), nn.BatchNorm2d(co), nn.ReLU(inplace=True),
                       nn.Conv2d(co, co, 3, padding=1), nn.BatchNorm2d(co), nn.ReLU(inplace=True),
                       nn.MaxPool2d(2)]
            c = co
        self.body = nn.Sequential(*layers)
        self.head = nn.Sequential(nn.AdaptiveAvgPool2d(1), nn.Flatten(), nn.Dropout(0.3),
                                  nn.Linear(ch[-1], n_classes))

    def forward(self, x):
        return self.head(self.body(x))  # x: [B,3,96,96] float in [0,1]


if __name__ == "__main__":
    import torch
    m = HandCnn()
    print(f"params: {sum(p.numel() for p in m.parameters()):,}")
    y = m(torch.randn(2, 3, 96, 96))
    print("output shape:", tuple(y.shape))
