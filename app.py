from flask import Flask, render_template, request, jsonify, send_file
import geopandas as gpd
import pandas as pd
import folium
import tempfile
import os
import time

app = Flask(__name__)

# Path to your Parquet file - Auto-detect in current directory
import os
import sys

def find_parquet_file():
    """Find parquet file in current directory or script directory"""
    # Get the directory where the script is located
    if getattr(sys, 'frozen', False):
        # Running as compiled executable
        script_dir = os.path.dirname(sys.executable)
    else:
        # Running as Python script
        script_dir = os.path.dirname(os.path.abspath(__file__))
    
    # Look for parquet files in order of preference
    possible_files = [
        'mgrs_grids.parquet',           # Full dataset
        'mgrs_grids_sample_25mb.parquet', # Sample dataset
        'mgrs_grids_compressed.parquet',   # Compressed dataset
        'mgrs_grids_minimal.parquet'       # Minimal dataset
    ]
    
    for filename in possible_files:
        # Check in script directory
        full_path = os.path.join(script_dir, filename)
        if os.path.exists(full_path):
            return full_path
        
        # Check in current working directory
        if os.path.exists(filename):
            return os.path.abspath(filename)
    
    # If no file found, return None
    return None

PARQUET_PATH = find_parquet_file()

if PARQUET_PATH is None:
    print("❌ No MGRS parquet file found!")
    print("📁 Please ensure one of these files is in the same directory as this script:")
    print("   - mgrs_grids.parquet")
    print("   - mgrs_grids_sample_25mb.parquet") 
    print("   - mgrs_grids_compressed.parquet")
    print("   - mgrs_grids_minimal.parquet")
    sys.exit(1)
else:
    print(f"✅ Found parquet file: {os.path.basename(PARQUET_PATH)}")
    file_size_mb = os.path.getsize(PARQUET_PATH) / (1024**2)
    print(f"📊 File size: {file_size_mb:.1f} MB")

# Cache for data info
data_info = None
df_cache = None

def get_data_info():
    """Get data structure info from Parquet file"""
    global data_info, df_cache
    
    if data_info is not None:
        return data_info
    
    print(f"Analyzing Parquet structure: {PARQUET_PATH}")
    try:
        # Load full data and take sample for analysis
        df = load_full_data()
        sample_df = df.head(5)
        
        columns = list(df.columns)
        
        # Find MGRS column
        mgrs_column = None
        for col in columns:
            if any(keyword in col.lower() for keyword in ['mgrs', 'grid', 'name', 'id']):
                mgrs_column = col
                break
        
        if mgrs_column is None:
            # Use first non-geometry column
            mgrs_column = [col for col in columns if col not in ['geometry_wkt']][0]
        
        # Find label column
        label_column = None
        for col in columns:
            if 'label' in col.lower():
                label_column = col
                break
        
        data_info = {
            'columns': columns,
            'mgrs_column': mgrs_column,
            'label_column': label_column,
            'has_label': label_column is not None,
            'sample_data': sample_df
        }
        
        print(f"✓ Columns: {columns}")
        print(f"✓ MGRS Column: {mgrs_column}")
        print(f"✓ Has labels: {'label' in columns}")
        
        return data_info
        
    except Exception as e:
        print(f"✗ Error analyzing Parquet: {e}")
        raise e

def load_full_data():
    """Load full Parquet data with caching"""
    global df_cache
    
    if df_cache is not None:
        return df_cache
    
    print("📖 Loading full Parquet data...")
    start_time = time.time()
    df_cache = pd.read_parquet(PARQUET_PATH)
    load_time = time.time() - start_time
    print(f"✅ Loaded {len(df_cache):,} records in {load_time:.2f} seconds")
    
    return df_cache

def query_grids_by_search(search_term, limit=50):
    """Query grids by search term using Pandas"""
    info = get_data_info()
    df = load_full_data()
    
    # Filter by search term
    mask = df[info['mgrs_column']].astype(str).str.contains(search_term, case=False, na=False)
    filtered_df = df[mask].head(limit)
    
    results = []
    for _, row in filtered_df.iterrows():
        label = 'Unknown'
        if info['has_label']:
            label = str(row.get(info['label_column'], 'Unknown'))
        
        results.append({
            'id': str(row[info['mgrs_column']]),
            'label': label
        })
    
    return results

def query_grids_by_ids(grid_ids):
    """Query specific grids by their IDs"""
    info = get_data_info()
    df = load_full_data()
    
    # Filter by grid IDs
    filtered_df = df[df[info['mgrs_column']].isin(grid_ids)]
    
    if filtered_df.empty:
        return None, info['mgrs_column']
    
    # Convert categorical columns back to strings for export compatibility
    for col in filtered_df.columns:
        if filtered_df[col].dtype.name == 'category':
            filtered_df = filtered_df.copy()
            filtered_df[col] = filtered_df[col].astype(str)
    
    # Convert WKT back to geometry
    gdf = gpd.GeoDataFrame(
        filtered_df.drop(columns=['geometry_wkt']),
        geometry=gpd.GeoSeries.from_wkt(filtered_df['geometry_wkt'])
    )
    
    return gdf, info['mgrs_column']

print(f"MGRS Visualizer initialized. Parquet file: {PARQUET_PATH}")
print(f"Using fast Parquet format - much faster than GPKG!")

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/api/search_grids', methods=['POST'])
def search_grids():
    """Search for MGRS grids by name/ID using efficient SQL query"""
    try:
        data = request.get_json()
        search_term = data.get('search', '').strip()
        
        if not search_term:
            return jsonify({'grids': []})
        
        # Use SQL query to search - much faster than loading entire file
        results = query_grids_by_search(search_term, limit=50)
        return jsonify({'grids': results})
        
    except Exception as e:
        print(f"Search error: {e}")
        return jsonify({'error': f'Search failed: {str(e)}'}), 500

@app.route('/api/visualize', methods=['POST'])
def visualize_grids():
    """Create map with selected MGRS grids using Parquet data"""
    try:
        data = request.get_json()
        grid_ids = data.get('grid_ids', [])
        
        if not grid_ids:
            return jsonify({'error': 'No grid IDs provided'}), 400
        
        print(f"Querying {len(grid_ids)} specific grids from Parquet...")
        
        # Query only the specific grids we need
        selected_gdf, mgrs_column = query_grids_by_ids(grid_ids)
        
        if selected_gdf is None or selected_gdf.empty:
            return jsonify({'error': 'No matching grids found'}), 404
        
        print(f"✓ Found {len(selected_gdf)} grids")
        
        # Create folium map
        bounds = selected_gdf.total_bounds
        center_lat = (bounds[1] + bounds[3]) / 2
        center_lon = (bounds[0] + bounds[2]) / 2
        
        m = folium.Map(location=[center_lat, center_lon], zoom_start=10)
        
        # Color mapping for labels
        color_map = {
            'rural': 'green',
            'metropolitan': 'red',
            'urban': 'blue',
            'suburban': 'orange'
        }
        
        # Add grids to map
        info = get_data_info()
        for idx, row in selected_gdf.iterrows():
            label = 'Unknown'
            if info['has_label'] and info['label_column'] in selected_gdf.columns:
                label = str(row.get(info['label_column'], 'Unknown'))
            color = color_map.get(str(label).lower(), 'gray')
            
            folium.GeoJson(
                row.geometry,
                style_function=lambda x, color=color: {
                    'fillColor': color,
                    'color': 'black',
                    'weight': 2,
                    'fillOpacity': 0.3
                },
                popup=folium.Popup(f"MGRS: {row[mgrs_column]}<br>Label: {label}", max_width=200),
                tooltip=f"{row[mgrs_column]} ({label})"
            ).add_to(m)
        
        # Fit map to bounds
        m.fit_bounds([[bounds[1], bounds[0]], [bounds[3], bounds[2]]])
        
        # Save map to temporary file
        map_html = m._repr_html_()
        
        return jsonify({
            'map_html': map_html,
            'grid_count': len(selected_gdf)
        })
        
    except Exception as e:
        print(f"Visualization error: {e}")
        return jsonify({'error': f'Visualization failed: {str(e)}'}), 500

@app.route('/api/export', methods=['POST'])
def export_grids():
    """Export selected grids as GeoJSON or GPKG using Parquet data"""
    try:
        data = request.get_json()
        grid_ids = data.get('grid_ids', [])
        export_format = data.get('format', 'geojson')  # 'geojson' or 'gpkg'
        
        if not grid_ids:
            return jsonify({'error': 'No grid IDs provided'}), 400
        
        print(f"Exporting {len(grid_ids)} grids as {export_format}...")
        
        # Query only the specific grids we need
        selected_gdf, mgrs_column = query_grids_by_ids(grid_ids)
        
        if selected_gdf is None or selected_gdf.empty:
            return jsonify({'error': 'No matching grids found'}), 404
        
        # Ensure proper CRS is set (GPKG requires it)
        if selected_gdf.crs is None:
            selected_gdf = selected_gdf.set_crs('EPSG:4326')  # WGS84
        
        # Create temporary file with proper Windows handling
        import tempfile
        import uuid
        
        # Create unique filename to avoid conflicts
        unique_id = str(uuid.uuid4())[:8]
        temp_dir = tempfile.gettempdir()
        
        if export_format == 'geojson':
            temp_filename = f"mgrs_grids_{unique_id}.geojson"
            mimetype = 'application/geo+json'
            download_filename = 'mgrs_grids.geojson'
        else:  # gpkg
            temp_filename = f"mgrs_grids_{unique_id}.gpkg"
            mimetype = 'application/geopackage+sqlite3'
            download_filename = 'mgrs_grids.gpkg'
        
        temp_filepath = os.path.join(temp_dir, temp_filename)
        
        try:
            if export_format == 'geojson':
                selected_gdf.to_file(temp_filepath, driver='GeoJSON')
            else:  # gpkg
                # Additional GPKG-specific handling
                try:
                    # Ensure all columns are compatible with GPKG
                    export_gdf = selected_gdf.copy()
                    
                    # Convert any remaining categorical columns to strings
                    for col in export_gdf.columns:
                        if export_gdf[col].dtype.name == 'category':
                            export_gdf[col] = export_gdf[col].astype(str)
                    
                    # Ensure column names are GPKG-compatible (no special characters)
                    export_gdf.columns = [col.replace(' ', '_').replace('-', '_') for col in export_gdf.columns]
                    
                    export_gdf.to_file(temp_filepath, driver='GPKG', layer='mgrs_grids')
                except Exception as gpkg_error:
                    print(f"GPKG export error: {gpkg_error}")
                    # Fallback to GeoJSON if GPKG fails
                    temp_filepath = temp_filepath.replace('.gpkg', '.geojson')
                    selected_gdf.to_file(temp_filepath, driver='GeoJSON')
                    download_filename = 'mgrs_grids_fallback.geojson'
                    mimetype = 'application/geo+json'
            
            print(f"✓ Exported {len(selected_gdf)} grids as {download_filename}")
            
            # Return file with proper cleanup
            def remove_file(response):
                try:
                    os.remove(temp_filepath)
                except:
                    pass
                return response
            
            response = send_file(temp_filepath, as_attachment=True, 
                               download_name=download_filename, mimetype=mimetype)
            
            # Schedule file cleanup after response is sent
            import atexit
            atexit.register(lambda: os.remove(temp_filepath) if os.path.exists(temp_filepath) else None)
            
            return response
            
        except Exception as file_error:
            print(f"File creation error: {file_error}")
            # Clean up on error
            if os.path.exists(temp_filepath):
                os.remove(temp_filepath)
            raise file_error
            
    except Exception as e:
        print(f"Export error: {e}")
        return jsonify({'error': f'Export failed: {str(e)}'}), 500

if __name__ == '__main__':
    print("Starting Flask server on http://localhost:5002")
    print("Press Ctrl+C to stop the server")
    app.run(debug=True, port=5002, host='0.0.0.0')