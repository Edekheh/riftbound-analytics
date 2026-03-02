FROM ubuntu:24.04

ARG DEBIAN_FRONTEND=noninteractive

# Podstawowe narzędzia do C/C++/Python + wygodne dodatki
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates \
    curl \
    wget \
    git \
    openssh-client \
    build-essential \
    cmake \
    ninja-build \
    gdb \
    pkg-config \
    python3 \
    python3-pip \
    python3-venv \
    libgomp1 \
    sudo \
    bash-completion \
    && rm -rf /var/lib/apt/lists/*

# Użytkownik "vscode" jak w typowych devcontainerach
RUN useradd -m -s /bin/bash vscode \
    && echo "vscode ALL=(ALL) NOPASSWD:ALL" > /etc/sudoers.d/vscode \
    && chmod 0440 /etc/sudoers.d/vscode

WORKDIR /workspaces
USER vscode
