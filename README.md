# Dashboard check agent (in progress)

Finds errors in a daily listening dashboard by checking it against raw logs.

## Done
- Builds a dashboard from Spotify streaming logs
- Plants four kinds of errors and tests for each one

## Next
- Add a Claude agent that investigates flagged days

## Run it
1. Download spotify_history.csv from
   https://www.kaggle.com/datasets/sgoutami/spotify-streaming-history
2. pip install pandas
3. python dashboard_checks.py