import streamlit as st
import yt_dlp
import pandas as pd
import datetime

# Page configuration
st.set_page_config(
    page_title="YouTube Channel Video Fetcher",
    page_icon="📹",
    layout="wide"
)

# Custom CSS for a better look
st.markdown("""
<style>
    .stButton>button {
        width: 100%;
        background-color: #FF0000;
        color: white;
    }
    .stDataFrame {
        width: 100%;
    }
</style>
""", unsafe_allow_html=True)

st.title("📹 YouTube Channel Video Fetcher")
st.markdown("Enter a YouTube channel or playlist URL to retrieve a list of all accessible videos.")


# Valid small playlist (short videos)
url = st.text_input("YouTube Channel/Playlist URL", placeholder="https://www.youtube.com/@ChannelName/videos")
deep_scan = st.checkbox("Deep Scan (Slower, but retrieves exact upload dates and more details)", value=False)


def fetch_entries(ydl, target_url):
    try:
        info = ydl.extract_info(target_url, download=False)
        if 'entries' in info:
            return list(info['entries'])
        return [info]
    except Exception:
        return []

def get_videos(url, deep_scan):
    ydl_opts = {
        'extract_flat': not deep_scan,
        'quiet': True,
        'ignoreerrors': True,
    }
    
    # Check if this is a channel URL (simple heuristic)
    # If it's a channel root, we want to scan specific tabs to ensure we get videos, not just tabs.
    is_channel_root = False
    if 'youtube.com/' in url:
        if '/@' in url or '/channel/' in url or '/user/' in url or '/c/' in url:
            # Check if it already points to a specific section
            if not any(sub in url for sub in ['/videos', '/shorts', '/streams', '/playlists', '/featured', '/community']):
                is_channel_root = True

    with st.spinner(f"Fetching videos... {'(Deep Scan active - this will take longer)' if deep_scan else ''}"):
        with yt_dlp.YoutubeDL(ydl_opts) as ydl:
            all_entries = []
            
            if is_channel_root:
                status_text = st.empty()
                
                # 1. Videos
                status_text.text("Scanning Videos tab...")
                v_entries = fetch_entries(ydl, f"{url.rstrip('/')}/videos")
                all_entries.extend(v_entries)
                
                # 2. Streams (Live)
                status_text.text("Scanning Live/Streams tab...")
                l_entries = fetch_entries(ydl, f"{url.rstrip('/')}/streams")
                all_entries.extend(l_entries)
                
                # 3. Shorts
                status_text.text("Scanning Shorts tab...")
                s_entries = fetch_entries(ydl, f"{url.rstrip('/')}/shorts")
                all_entries.extend(s_entries)
                
                status_text.empty()
                
                # Deduplicate by ID just in case
                unique_entries = {}
                for entry in all_entries:
                    if entry and entry.get('id'):
                        unique_entries[entry['id']] = entry
                
                if unique_entries:
                    return list(unique_entries.values())
                else: 
                     # Fallback to original URL if tabs failed (e.g. empty channel or custom layout)
                     return fetch_entries(ydl, url)
            else:
                return fetch_entries(ydl, url)


if 'videos' not in st.session_state:
    st.session_state.videos = []

if st.button("Fetch Videos"):
    if url:
        # Clear previous results
        st.session_state.videos = []
        
        fetched_videos = get_videos(url, deep_scan)
        
        if fetched_videos:
            st.success(f"Found {len(fetched_videos)} videos!")
            st.session_state.videos = fetched_videos
        else:
            st.warning("No videos found. Make sure the link is correct and the channel has public videos.")
    else:
        st.warning("Please enter a URL.")

# Display results if available
if st.session_state.videos:
    videos = st.session_state.videos
    
    # Process data for display
    video_data = []
    video_options = {} # Map title -> url for the selector
    
    for i, v in enumerate(videos):
        if v: # Check if video entry is not None
            # Format Date
            raw_date = v.get('upload_date')
            formatted_date = "N/A"
            if raw_date and len(raw_date) == 8:
                formatted_date = f"{raw_date[:4]}-{raw_date[4:6]}-{raw_date[6:]}"
            
            # Better URL extraction logic
            video_url = v.get('webpage_url')
            if not video_url:
                video_url = v.get('url')
            
            if not video_url and v.get('id'):
                    video_url = f"https://www.youtube.com/watch?v={v.get('id')}"


            title = v.get('title', 'N/A')
            # Create a unique label for the dropdown
            label = f"{title} ({formatted_date})" if deep_scan else title
            video_options[label] = video_url
            
            row = {
                'Title': title,
                'URL': video_url if video_url else 'N/A',
                'Duration (s)': v.get('duration'),  # None if missing — avoids ArrowInvalid on 'N/A'
                'View Count': v.get('view_count'),  # None if missing — avoids ArrowInvalid on 'N/A'
            }
            if deep_scan:
                row['Upload Date'] = formatted_date

            video_data.append(row)
    
    df = pd.DataFrame(video_data)
    
    # Clean up URL if it's just an ID in the dataframe
    def fix_url(u):
        if u and 'youtube.com' not in u and 'youtu.be' not in u:
            return f"https://www.youtube.com/watch?v={u}"
        return u
        
    df['URL'] = df['URL'].apply(fix_url)
    
    # Display stats
    st.dataframe(
        df,
        column_config={
            "URL": st.column_config.LinkColumn("Video Link"),
            "View Count": st.column_config.NumberColumn("Views"),
        },
        width='stretch'
    )
    
    # CSV Download
    csv = df.to_csv(index=False).encode('utf-8')
    st.download_button(
        "Download CSV List",
        csv,
        "youtube_videos.csv",
        "text/csv",
        key='download-csv'
    )

    st.markdown("---")
    st.subheader("⬇️ Download Videos")
    

    download_mode = st.radio("Download Type", ["Video (MP4)", "Audio Only (MP3)"])
    
    # Select All Toggle
    all_options = list(video_options.keys())
    container = st.container()
    all = st.checkbox("Select All Videos")
    
    if all:
        selected_labels = container.multiselect("Select videos to download", all_options, default=all_options)
    else:
        selected_labels = container.multiselect("Select videos to download", all_options)
    
    if st.button("Start Download"):
        if selected_labels:
            progress_bar = st.progress(0)
            status_text = st.empty()
            
            download_path = "/Users/lordem/Desktop/Videos/KS"
            
            for idx, label in enumerate(selected_labels):
                video_url = video_options[label]
                if not video_url or video_url == 'N/A':
                    st.error(f"Cannot download {label}: Invalid URL")
                    continue
                    
                status_text.text(f"Downloading: {label}...")
                
                try:
                    ydl_opts_download = {
                        'outtmpl': f'{download_path}/%(title)s.%(ext)s',
                        'quiet': True,
                    }
                    
                    if download_mode == "Audio Only (MP3)":
                        ydl_opts_download['format'] = 'bestaudio/best'
                        ydl_opts_download['postprocessors'] = [{
                            'key': 'FFmpegExtractAudio',
                            'preferredcodec': 'mp3',
                            'preferredquality': '192',
                        }]
                    else:
                        ydl_opts_download['format'] = 'bestvideo[ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best'
                    
                    with yt_dlp.YoutubeDL(ydl_opts_download) as ydl:
                        ydl.download([video_url])
                        
                except Exception as e:
                    st.error(f"Error downloading {label}: {str(e)}")
                
                progress_bar.progress((idx + 1) / len(selected_labels))
                
            status_text.success(f"Benchmarks complete! Files saved to `{download_path}` folder.")
        else:
            st.warning("Please select at least one video.")

st.markdown("---")
st.caption("Note: This tool uses `yt-dlp` to fetch metadata. It can find public videos and unlisted videos properly linked in playlists, but cannot access private videos.")
