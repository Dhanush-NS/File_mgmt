import streamlit as st
import requests
import os
import base64

BASE_URL = "http://127.0.0.1:2300"

st.title("📂 File Upload & Management")

# Initialize session state
if "token" not in st.session_state:
    st.session_state.token = None

menu = st.sidebar.selectbox("Menu", ["Signup", "Login", "File_Upload"])

# ---------------- Signup ----------------
if menu == "Signup":
    st.subheader("Create an account")
    username = st.text_input("Username")
    password = st.text_input("Password", type="password")
    if st.button("Signup"):
        try:
            res = requests.post(f"{BASE_URL}/signup", json={"username": username, "password": password})
            if res.status_code == 200:
                st.success("Account created successfully! Please login.")
            else:
                st.error(res.json().get("error", "Signup failed"))
        except Exception as e:
            st.error(f"Connection error: {str(e)}")

# ---------------- Login ----------------
elif menu == "Login":
    st.subheader("Login")
    username = st.text_input("Username")
    password = st.text_input("Password", type="password")
    if st.button("Login"):
        try:
            res = requests.post(f"{BASE_URL}/login", json={"username": username, "password": password})
            data = res.json()
            if "token" in data:
                st.session_state.token = data["token"]
                st.success("✅ Login successful!")
            else:
                st.error(data.get("error", "Login failed"))
        except Exception as e:
            st.error(f"Connection error: {str(e)}")

# ---------------- File Upload ----------------
elif menu == "File_Upload":
    if not st.session_state.token:
        st.error("⚠️ You must log in first to upload or view files!")
    else:
        headers = {"Authorization": f"Bearer {st.session_state.token}"}

        # Upload multiple files
        st.subheader("📤 Upload Files")
        uploaded_files = st.file_uploader(
            "Select files to upload", 
            type=None, 
            accept_multiple_files=True
        )
        
        if uploaded_files and st.button("Upload Files"):
            try:
                files = [("files", (file.name, file, file.type)) for file in uploaded_files]
                res = requests.post(f"{BASE_URL}/upload_file", files=files, headers=headers)
                if res.status_code == 201:
                    st.success(res.json().get("message", "Files uploaded successfully!"))
                else:
                    st.error(res.json().get("error", "Upload failed"))
            except Exception as e:
                st.error(f"Upload error: {str(e)}")

     # List files with download buttons
        st.subheader("📁 Uploaded Files")
        try:
            res = requests.get(f"{BASE_URL}/list_files", headers=headers)
            if res.status_code == 200:
                files = res.json().get("uploaded_files", [])
                if not files:
                    st.info("No files uploaded yet.")
                else:
                    for i, file_info in enumerate(files, start=1):
                        # Handle both old format (just filename) and new format (file info object)
                        if isinstance(file_info, dict):
                            filename = file_info.get("filename")
                            file_size = file_info.get("size", 0)
                            # Convert bytes to human readable format
                            if file_size > 1024*1024:
                                size_str = f"{file_size/(1024*1024):.1f} MB"
                            elif file_size > 1024:
                                size_str = f"{file_size/1024:.1f} KB"
                            else:
                                size_str = f"{file_size} B"
                        else:
                            filename = file_info
                            size_str = "Unknown size"
                        
                        col1, col2, col3 = st.columns([5, 1.5, 1.5])
                        with col1:
                            st.write(f"**{i}. {filename}**")
                            if isinstance(file_info, dict):
                                st.caption(f"Size: {size_str}")
                        
                        with col2:
                            # Download button that actually works
                            if st.button("⬇️ Download", key=f"download_{i}"):
                                try:
                                    # Make request to download file
                                    download_res = requests.get(f"{BASE_URL}/read_file/{filename}")
                                    if download_res.status_code == 200:
                                        # Create download link
                                        b64_data = base64.b64encode(download_res.content).decode()
                                        
                                        # Determine file type for proper MIME type
                                        file_ext = filename.lower().split('.')[-1] if '.' in filename else ''
                                        mime_types = {
                                            'pdf': 'application/pdf',
                                            'txt': 'text/plain',
                                            'jpg': 'image/jpeg',
                                            'jpeg': 'image/jpeg',
                                            'png': 'image/png',
                                            'gif': 'image/gif',
                                            'doc': 'application/msword',
                                            'docx': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document',
                                            'xls': 'application/vnd.ms-excel',
                                            'xlsx': 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
                                        }
                                        mime_type = mime_types.get(file_ext, 'application/octet-stream')
                                        
                                        # Create download link
                                        href = f'data:{mime_type};base64,{b64_data}'
                                        st.markdown(
                                            f'<a href="{href}" download="{filename}" style="text-decoration: none;">'
                                            f'<button style="background-color:#4CAF50; color:white; border:none; '
                                            f'padding:8px 16px; border-radius:5px; cursor:pointer; font-size:14px;">'
                                            f'📥 Download {filename}</button></a>',
                                            unsafe_allow_html=True
                                        )
                                        st.success(f"✅ {filename} is ready for download!")
                                    else:
                                        st.error(f"Failed to download {filename}")
                                except Exception as e:
                                    st.error(f"Download error for {filename}: {str(e)}")
                        
                        with col3:
                            # Delete button with confirmation
                            if st.button("🗑️ Delete", key=f"delete_{i}"):
                                # Add confirmation in session state
                                st.session_state[f"confirm_delete_{i}"] = True
                            
                            # Show confirmation if delete was clicked
                            if st.session_state.get(f"confirm_delete_{i}", False):
                                st.warning(f"Delete {filename}?")
                                col_yes, col_no = st.columns(2)
                                with col_yes:
                                    if st.button("✅ Yes", key=f"confirm_yes_{i}"):
                                        try:
                                            delete_res = requests.delete(f"{BASE_URL}/delete_file/{filename}", headers=headers)
                                            if delete_res.status_code == 200:
                                                st.success(f"✅ {filename} deleted successfully!")
                                                st.session_state[f"confirm_delete_{i}"] = False
                                                st.rerun()
                                            else:
                                                st.error(f"Failed to delete {filename}")
                                        except Exception as e:
                                            st.error(f"Delete error: {str(e)}")
                                with col_no:
                                    if st.button("❌ No", key=f"confirm_no_{i}"):
                                        st.session_state[f"confirm_delete_{i}"] = False
                                        st.rerun()
            else:
                st.error("❌ Could not fetch file list")
        except Exception as e:
            st.error(f"Error fetching files: {str(e)}")