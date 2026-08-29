# NSE F&O Participant Open Interest Dashboard

FII-focused analysis dashboard with Nifty prediction for tomorrow.

## Features

- **Auto-download** NSE F&O participant-wise Open Interest data on app launch
- **Manual upload** fallback for CSV files when auto-download fails
- **FII analysis**: Net positions, PCR, day-over-day changes, smart money vs retail divergence
- **Visual analysis**: FII trend charts, category comparison, net position bars
- **Support & Resistance**: Pivot-based S/R levels from current Nifty price
- **Nifty prediction**: Composite signal scoring (0-100%) with scenario-based output
- **2-4 weeks rolling data**: Historical trend analysis

## Quick Start

```bash
# Run the dashboard
python run.bat
# or manually:
python -m streamlit run app.py --server.headless=True --server.port=8501
```

Open http://localhost:8501 in your browser.

## How It Works

### Data Sources
1. **NSE Website**: Downloads `fao_participant_oi_DDMMYYYY.csv` via nselib or requests
2. **Manual Upload**: Upload CSV files when auto-download fails
3. **Current Nifty Level**: Enter for Support/Resistance analysis

### Prediction Methodology
The predictor uses 7 weighted signals:
- FII Index Futures Net (25%)
- FII Net Position Trend (20%)
- Client vs FII Divergence (15%)
- FII Options PCR (15%)
- Support/Resistance Position (10%)
- Max Pain Magnet (10%)
- OI Price Matrix (5%)

### Reading the Output
- **Direction**: Bullish/Bearish/Sideways
- **Confidence**: 0-100% composite score
- **Scenarios**: Condition-based targets (e.g., "If holds support → target resistance")

## File Structure

```
nse_fo_dashboard/
├── app.py                  # Streamlit dashboard
├── config.py               # Configuration
├── data/participant/       # Downloaded CSV files
├── services/               # Data download & parsing
├── analysis/               # Metrics, S/R, prediction
└── run.bat                 # Launch script
```

## CSV Format
NSE participant-wise OI CSV files are expected in the format:
```
"Participant wise Open Interest (no. of contracts) in Equity Derivatives as on DD-MMM-YYYY"
Client Type,Future Index Long,Future Index Short,...
FII,24157,226790,...
```