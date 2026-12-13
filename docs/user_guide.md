# User Guide: How to Meet Your Alter-Ego

Alter-ego runs entirely on your own computer. See the README for installation.

## Step 1: Get your data

1. Go to [Google Takeout](https://takeout.google.com/).
2. Deselect all, then select **YouTube and YouTube Music**.
3. Click "All YouTube data included" and select **only** "history".
4. Choose **JSON** as the format for the history.
5. Create the export and wait for the email.
6. Download the `takeout-....zip` file.

## Step 2: Upload

1. Open the app at `http://127.0.0.1:3000`.
2. Drop the zip (or the `watch-history.json` file) into the upload zone.
3. The file is checked first. If it is not a valid YouTube history (for example the HTML version, or an empty export), you get a clear error and nothing is changed.

## Step 3: Analysis

The processing page shows progress while the app:

- reads and cleans your history (ads, searches and duplicates are dropped);
- creates embeddings for each unique video;
- tags videos with a category and a mood, using the local model;
- builds your overview statistics and a persona for the twin.

Nothing leaves your machine. The first run can take a while if the language model has to load first.

## Step 4: Chat

- **Text**: type a question. Counting and ranking questions are answered exactly from your data; "what did I watch about..." questions use search.
- **Voice**: press the microphone to speak; the twin answers out loud and its mouth moves with the audio.
- **Evidence**: answers list the videos they are based on and show how well-grounded they are (strong, weak, none, or exact). Use the thumbs to rate an answer.

## Step 5: Wrapped

Open the Wrapped page for your scorecard. Download it as a PNG to share.

## Step 6: Delete your data

Use "Delete my data" to remove your session and everything stored for it from the local database.
