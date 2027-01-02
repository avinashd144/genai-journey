"""Weekly NHTSA complaint dashboard: trends, spikes and the complaints behind.

Run it from the project folder with:  streamlit run dashboard.py
"""
import pandas as pd
import streamlit as st

st.set_page_config(page_title='Complaint spikes', layout='wide')


@st.cache_data
def load_data():
    weekly = pd.read_parquet('data/curated/weekly_counts.parquet')
    predictions = pd.read_parquet('data/curated/predictions.parquet')
    predictions['week'] = (predictions['received']
                           .dt.to_period('W-SUN').dt.start_time)
    return weekly, predictions


weekly, predictions = load_data()

st.title('NHTSA complaints by predicted system')
st.caption("Model years 2019 to 2021, complaints received 2020 to 2024. "
           "Each complaint's system is predicted by a TF-IDF model "
           "(test macro-F1 0.86).")

# 1. Trends: weekly complaints for the systems you pick
systems = sorted(weekly['predicted'].unique())
chosen = st.multiselect('Systems', systems,
                        default=['FORWARD COLLISION AVOIDANCE'])
trend = (weekly[weekly['predicted'].isin(chosen)]
         .pivot(index='week', columns='predicted', values='complaints'))
st.line_chart(trend)

# 2. Spikes: at least double the week before, and at least 30 complaints
st.subheader('Spikes: at least double the week before, and 30 or more')
spikes = (weekly[weekly['spike']].drop(columns='spike')
          .sort_values('week', ascending=False))
st.dataframe(spikes, hide_index=True)

# 3. Drill-down: the complaints behind one spike
st.subheader('The complaints behind a spike')
labels = [f'{week:%d %b %Y}, {system}'
          for week, system in zip(spikes['week'], spikes['predicted'])]
choice = st.selectbox('Spike', range(len(spikes)),
                      format_func=lambda i: labels[i])
picked = spikes.iloc[choice]
behind = predictions[(predictions['week'] == picked['week'])
                     & (predictions['predicted'] == picked['predicted'])]

left, right = st.columns(2)
left.write('Makes')
left.bar_chart(behind['make'].value_counts().head(10))
right.write('Models')
right.bar_chart((behind['make'] + ' ' + behind['model_name'])
                .value_counts().head(10))
columns = ['ODINO', 'received', 'make', 'model_name', 'confidence', 'text']
st.dataframe(behind.reset_index()[columns]
             .sort_values('confidence', ascending=False), hide_index=True)