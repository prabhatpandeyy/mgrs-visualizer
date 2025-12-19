# 🗺️ MGRS Grid Visualizer

Interactive web application for visualizing MGRS (Military Grid Reference System) grids with 24+ million records.

## ✨ Features

- 🔍 **Search**: Find MGRS grids by name/ID from 24+ million records
- 🗺️ **Interactive Maps**: Visualize grids with color-coded labels (Rural, Urban, Metropolitan, Suburban)
- 📤 **Export**: Download selected grids as GeoJSON or GPKG files
- ⚡ **Fast Performance**: Optimized Parquet format for quick loading
- 🌐 **Web Interface**: User-friendly browser-based interface

## 🚀 Quick Start

### Local Development
```bash
# Clone repository
git clone https://github.com/YOUR_USERNAME/mgrs-visualizer.git
cd mgrs-visualizer

# Install dependencies
pip install -r requirements.txt

# Run application
python app.py

# Open browser to http://localhost:5002
```

### Online Deployment
This repository is configured for easy deployment to:
- **Render.com** (recommended)
- **Railway.app**
- **Heroku**
- **Docker**

See deployment configurations in the repository.

## 📊 Data

- **Full Dataset**: 24,491,032 MGRS grid records (925MB)
- **Sample Dataset**: 25,000 representative records (1MB)
- **Format**: Optimized Parquet for fast loading
- **Coverage**: Global MGRS grid system
- **Labels**: Rural, Urban, Metropolitan, Suburban classifications

## 🔧 Technology Stack

- **Backend**: Python Flask
- **Frontend**: HTML/CSS/JavaScript
- **Maps**: Folium (Leaflet-based)
- **Data**: GeoPandas, Pandas, Parquet
- **Deployment**: Docker, Gunicorn

## 📁 File Structure

```
mgrs-visualizer/
├── app.py                          # Main Flask application
├── requirements.txt                # Python dependencies
├── templates/
│   └── index.html                 # Web interface
├── mgrs_grids.parquet             # Full dataset (Git LFS)
├── mgrs_grids_sample_25mb.parquet # Sample dataset
├── render.yaml                    # Render.com config
├── railway.json                   # Railway.app config
├── Dockerfile                     # Docker config
└── README.md                      # This file
```

## 🌐 Live Demo

[Add your deployed URL here]

## 🤝 Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Submit a pull request

## 📄 License

MIT License - feel free to use and modify!

## 🙏 Acknowledgments

- MGRS grid data processing and optimization
- Flask and GeoPandas communities
- Folium for beautiful interactive maps
