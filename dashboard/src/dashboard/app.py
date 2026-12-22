import streamlit as st

st.set_page_config(page_title="Elpriser och väder", layout="wide")

pages = [
    st.Page("overview.py", title="Översikt", default=True),
    st.Page("raw_data.py", title="Rådata"),
]
st.navigation(pages).run()
