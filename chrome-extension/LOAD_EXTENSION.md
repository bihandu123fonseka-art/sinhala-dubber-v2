# How to Load the Extension in Chrome

## Step-by-Step Instructions

### 1. Open Chrome Extensions Page
- Open Google Chrome
- Type in address bar: `chrome://extensions/`
- Press Enter

### 2. Enable Developer Mode
- Look for **"Developer mode"** toggle in the top-right corner
- Click to enable it (it should turn blue/on)

### 3. Load the Extension
- Click the **"Load unpacked"** button (appears after enabling Developer mode)
- Navigate to: `C:\Users\User\Desktop\YT\sinhala-dubber-v2\chrome-extension`
- Click **"Select Folder"**

### 4. Verify It Loaded
You should see:
- ✅ Extension card appears with name "YouTube Sinhala Dubbing"
- ✅ No errors shown
- ✅ Extension ID is generated

## Troubleshooting

### Error: "Manifest file is missing or unreadable"
**Fix:** Make sure you selected the `chrome-extension` folder, not the parent folder.

### Error: "Required field missing"
**Fix:** The manifest.json has been updated to not require icons. Reload the page and try again.

### Error: "Service worker failed to load"
**Fix:** Check that `src/background/service-worker.js` exists in the folder.

### Extension loads but doesn't work
1. Click the extension icon (puzzle piece) in Chrome toolbar
2. Pin the Sinhala Dubber extension
3. Open Settings (right-click extension → Options)
4. Add your backend WebSocket URL
5. Test connection

## Quick Test

After loading:
1. Open any YouTube video
2. Click the extension icon
3. Click "Start Dubbing" button
4. Check for errors in the popup

If you see "Not on YouTube", that's expected - you need to be on a YouTube video page.

## Next Steps

1. **Deploy Backend**: See backend/huggingface-spaces/QUICKSTART.md
2. **Configure URL**: Add your WebSocket URL in extension settings
3. **Test**: Open YouTube and click the dubbing button in the player

## Getting Help

If it still doesn't work:
1. Open Chrome DevTools (F12)
2. Go to Console tab
3. Look for errors
4. Check if service worker is registered in chrome://serviceworker-internals/
