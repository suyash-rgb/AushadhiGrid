import streamlit as st

st.set_page_config(
    page_title="AushadhiGrid",
    page_icon="🩺",
    layout="wide",
    initial_sidebar_state="expanded",
)


def main() -> None:
    st.title("AushadhiGrid")
    st.caption("Streamlit starter application")

    with st.sidebar:
        st.header("Navigation")
        page = st.radio("Select a view", ["Overview", "Settings"])

    if page == "Overview":
        st.subheader("Welcome")
        st.write("Your Streamlit project is ready. Edit `app.py` to start building.")

        col1, col2, col3 = st.columns(3)
        col1.metric("Status", "Online")
        col2.metric("Framework", "Streamlit")
        col3.metric("Environment", "Ready")

        name = st.text_input("Enter your name", placeholder="Type here...")
        if name:
            st.success(f"Hello, {name}!")
    else:
        st.subheader("Settings")
        st.info("Configure application options and secrets in `.streamlit/`.")


if __name__ == "__main__":
    main()
