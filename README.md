# openbeers-sever

Server backend for OpenBEERS

## Installation

Import all submodules

```sh
git submodule update --init --recursive
```

### Install UV

install uv (if not present already)

https://docs.astral.sh/uv/getting-started/installation/

### Install dependencies

Install uv, then

```bash
uv sync
```

### Install PostgreSQL/PostGIS/Redis

**MacOS (New, to be tested fully)**

1) install postgres and redis

New, (to be tested from scratch):

```sh 
brew install postgresql
brew install redis
```

2) and/or

Install postgresql GUI

https://www.postgresql.org/

**Ubuntu (TBT)**

```sh 
sudo apt install postgresql
sudo apt install redis-server
sudo systemctl enable redis-server
sudo systemctl start redis-server
```

**Windows (WSL2)**
 
This is a basic [WSL](https://learn.microsoft.com/en-us/windows/wsl/install) installation to get a simple test environment on your machine. It will be updated later on with more secure practices
1. **Update and install posgresql packages on your WSL**:
	```bash
    sudo apt update;
    sudo apt install postgresql postgresql-contrib;
    ```
2. **Verify the installation** by checking the PostgreSQL version:
    ```bash
    psql --version
    ```
3. **Set a password for the default PostgreSQL user**:
    ```bash
    sudo passwd postgres
    ```
4. **Switch to the PostgreSQL user** and access the PostgreSQL prompt:
    ```bash
    psql -U postgres
    ```
5. **Create your very own OpenBEERS database**:
    ```bash
    createdb OpenBEERS
    ```
6. **Connect to your new database**:
    ```bash
    \c OpenBEERS
    ```
7. Back on your windows machine, in your %UserProfile% directory, create a .wslconfig file if you do not already have one and add the following line to it (only works on WSL2). This will allow seamless port forwarding.
```
networkingMode=mirrored
```

###  Initialize database + extensions

1) Create DB server from the postgresql GUI (name=OpenBEERS)

2) Create the database

```sql
create database openbeers;
```

2) Enable PostGIS and PostGIS Raster extensions

```sql 
create extension postgis;
create extension postgis_raster;
create extension postgis_sfcgal;
create extension fuzzystrmatch;
```

### Config 

1) Install and build CitySim

https://github.com/kaemco/CitySim-Solver

2) Copy ```_config_dev.yml``` to ```config.yml```and adapt paths if needed

## Run the server (debug)

```bash
uv run run-dev
```

Control the postgresql and redis servers are running.

```bash
redis-server
```

## Run the server (production)

```bash
uv run run-prod
```

## Initialize the database

Import global (world) data:

```bash
uv run openbeers world import-data
uv run openbeers municipality import-zone-files
uv run openbeers energy import-historical-data
uv run openbeers energy import-pv-installations
uv run openbeers zone import-zones-data
```

## Build Docker container

```bash
docker build -t openbeers.backend --platform=linux/amd64 .
```
