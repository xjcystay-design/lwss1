import streamlit as st
import requests
from bs4 import BeautifulSoup
import time
import random
import csv
import json
import pandas as pd
from typing import List, Dict, Optional
from dataclasses import dataclass, asdict
import re
from pathlib import Path
from urllib.parse import unquote, quote
import io


@dataclass
class Paper:
    title: str
    authors: List[str]
    year: int
    citation_count: int
    abstract: str
    url: str
    pdf_url: Optional[str]
    venue: str
    source: str


class PsychologyManagementSearcher:
    def __init__(self, delay_range: tuple = (2, 5)):
        self.delay_range = delay_range
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'zh-CN,zh;q=0.9,en;q=0.8',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
        })

        self.sources = {
            'google_scholar': self._search_google_scholar,
            'apa_psycnet': self._search_apa_psycnet,
            'springer_psychology': self._search_springer_psychology,
            'frontiers_psychology': self._search_frontiers_psychology,
            'plos_one': self._search_plos_one,
            'sage_management': self._search_sage_management,
            'emerald_management': self._search_emerald_management,
            'tandf_management': self._search_tandf_management,
            'wiley_management': self._search_wiley_management,
        }

        self.journal_lists = {
            'psychology_top': [
                'Journal of Applied Psychology',
                'Psychological Science',
                'Journal of Personality and Social Psychology',
                'American Psychologist',
                'Psychological Review',
                'Journal of Experimental Psychology: General',
                'Personality and Social Psychology Bulletin',
                'Journal of Consulting and Clinical Psychology',
                'Developmental Psychology',
                'Cognitive Psychology',
                'Social Psychology and Personality Science',
                'Clinical Psychological Science',
                'Emotion',
                'Journal of Neuroscience, Psychology, and Behavioral Sciences',
                'Frontiers in Psychology',
                'PLOS ONE'
            ],
            'management_top': [
                'Academy of Management Journal',
                'Journal of Management',
                'Strategic Management Journal',
                'Administrative Science Quarterly',
                'Organization Science',
                'Management Science',
                'Journal of International Business Studies',
                'Harvard Business Review',
                'MIT Sloan Management Review',
                'California Management Review',
                'Journal of Business Ethics',
                'Leadership Quarterly',
                'Human Relations',
                'Journal of Organizational Behavior',
                'Organizational Behavior and Human Decision Processes',
                'Journal of Applied Psychology'
            ]
        }

    def _random_delay(self):
        delay = random.uniform(*self.delay_range)
        time.sleep(delay)

    def search_papers(self, query: str, num_results: int = 10, sources: Optional[List[str]] = None, progress_callback=None) -> List[Paper]:
        if sources is None:
            sources = list(self.sources.keys())

        all_papers = []
        results_per_source = max(1, num_results // len(sources))

        for i, source in enumerate(sources):
            if source not in self.sources:
                continue

            if progress_callback:
                progress_callback(i + 1, len(sources), source)

            try:
                papers = self.sources[source](query, results_per_source)
                all_papers.extend(papers)
                self._random_delay()
            except Exception as e:
                pass

        all_papers = all_papers[:num_results]
        return all_papers

    def _search_google_scholar(self, query: str, num_results: int) -> List[Paper]:
        url = "https://scholar.google.com/scholar"
        params = {
            'q': query,
            'hl': 'zh-CN',
            'as_vis': 1
        }

        response = self.session.get(url, params=params, timeout=30)
        soup = BeautifulSoup(response.text, 'html.parser')
        results = soup.find_all('div', class_='gs_r gs_or gs_scl')

        papers = []
        for result in results[:num_results]:
            try:
                paper = self._parse_google_scholar_result(result)
                if paper:
                    papers.append(paper)
            except:
                continue

        return papers

    def _parse_google_scholar_result(self, result) -> Optional[Paper]:
        title_elem = result.find('h3', class_='gs_rt')
        if not title_elem:
            return None

        title_link = title_elem.find('a')
        if title_link:
            title = title_link.get_text()
            url = title_link.get('href', '')
        else:
            title = title_elem.get_text()
            url = ''

        authors_elem = result.find('div', class_='gs_a')
        authors_info = authors_elem.get_text() if authors_elem else ''
        authors, year, venue = self._parse_authors_info(authors_info)

        citation_elem = result.find('div', class_='gs_fl')
        citation_count = self._parse_citation_count(citation_elem) if citation_elem else 0

        abstract_elem = result.find('div', class_='gs_rs')
        abstract = abstract_elem.get_text() if abstract_elem else ''

        pdf_link = result.find('div', class_='gs_ggs gs_fl')
        pdf_url = pdf_link.find('a').get('href') if pdf_link and pdf_link.find('a') else None

        return Paper(
            title=title,
            authors=authors,
            year=year,
            citation_count=citation_count,
            abstract=abstract,
            url=url,
            pdf_url=pdf_url,
            venue=venue,
            source='Google Scholar'
        )

    def _search_apa_psycnet(self, query: str, num_results: int) -> List[Paper]:
        url = "https://psycnet.apa.org/record/search"
        params = {
            'q': query,
            'sort': 'relevance'
        }

        try:
            response = self.session.get(url, params=params, timeout=30)
            soup = BeautifulSoup(response.text, 'html.parser')
            results = soup.find_all('div', class_='result-item')

            papers = []
            for result in results[:num_results]:
                try:
                    paper = self._parse_apa_result(result)
                    if paper:
                        papers.append(paper)
                except:
                    continue

            return papers
        except:
            return []

    def _parse_apa_result(self, result) -> Optional[Paper]:
        title_elem = result.find('h3')
        if not title_elem:
            return None

        title = title_elem.get_text().strip()

        link = title_elem.find('a')
        url = link.get('href', '') if link else ''

        authors_elem = result.find('div', class_='authors')
        authors = []
        if authors_elem:
            authors = [a.strip() for a in authors_elem.get_text().split(',')]

        abstract_elem = result.find('div', class_='abstract')
        abstract = abstract_elem.get_text().strip() if abstract_elem else ''

        journal_elem = result.find('div', class_='journal')
        venue = journal_elem.get_text().strip() if journal_elem else ''

        year = 0
        year_match = re.search(r'\b(19|20)\d{2}\b', venue)
        if year_match:
            year = int(year_match.group())

        pdf_url = None

        return Paper(
            title=title,
            authors=authors,
            year=year,
            citation_count=0,
            abstract=abstract,
            url=url,
            pdf_url=pdf_url,
            venue=venue,
            source='APA PsycNET'
        )

    def _search_springer_psychology(self, query: str, num_results: int) -> List[Paper]:
        url = "https://link.springer.com/search"
        params = {
            'q': query,
            'subject': 'Psychology',
            'p': num_results
        }

        try:
            response = self.session.get(url, params=params, timeout=30)
            soup = BeautifulSoup(response.text, 'html.parser')
            results = soup.find_all('li', class_='app-card-open')

            papers = []
            for result in results[:num_results]:
                try:
                    paper = self._parse_springer_result(result)
                    if paper:
                        papers.append(paper)
                except:
                    continue

            return papers
        except:
            return []

    def _parse_springer_result(self, result) -> Optional[Paper]:
        title_elem = result.find('h3')
        if not title_elem:
            return None

        title = title_elem.get_text().strip()

        link = title_elem.find('a')
        url = link.get('href', '') if link else ''

        authors_elem = result.find('div', class_='authors')
        authors = []
        if authors_elem:
            authors = [a.strip() for a in authors_elem.get_text().split(',')]

        abstract_elem = result.find('div', class_='abstract')
        abstract = abstract_elem.get_text().strip() if abstract_elem else ''

        journal_elem = result.find('div', class_='journal')
        venue = journal_elem.get_text().strip() if journal_elem else ''

        year = 0
        year_match = re.search(r'\b(19|20)\d{2}\b', venue)
        if year_match:
            year = int(year_match.group())

        pdf_url = None

        return Paper(
            title=title,
            authors=authors,
            year=year,
            citation_count=0,
            abstract=abstract,
            url=url,
            pdf_url=pdf_url,
            venue=venue,
            source='Springer Psychology'
        )

    def _search_frontiers_psychology(self, query: str, num_results: int) -> List[Paper]:
        url = "https://www.frontiersin.org/search"
        params = {
            'q': query,
            'subject': 'Psychology',
            'size': num_results
        }

        try:
            response = self.session.get(url, params=params, timeout=30)
            soup = BeautifulSoup(response.text, 'html.parser')
            results = soup.find_all('div', class_='journal-article')

            papers = []
            for result in results[:num_results]:
                try:
                    paper = self._parse_frontiers_result(result)
                    if paper:
                        papers.append(paper)
                except:
                    continue

            return papers
        except:
            return []

    def _parse_frontiers_result(self, result) -> Optional[Paper]:
        title_elem = result.find('h2')
        if not title_elem:
            return None

        title = title_elem.get_text().strip()

        link = title_elem.find('a')
        url = link.get('href', '') if link else ''

        authors_elem = result.find('div', class_='authors')
        authors = []
        if authors_elem:
            authors = [a.strip() for a in authors_elem.get_text().split(',')]

        abstract_elem = result.find('div', class_='abstract')
        abstract = abstract_elem.get_text().strip() if abstract_elem else ''

        journal_elem = result.find('div', class_='journal')
        venue = journal_elem.get_text().strip() if journal_elem else ''

        year = 0
        year_match = re.search(r'\b(19|20)\d{2}\b', venue)
        if year_match:
            year = int(year_match.group())

        pdf_url = None

        return Paper(
            title=title,
            authors=authors,
            year=year,
            citation_count=0,
            abstract=abstract,
            url=url,
            pdf_url=pdf_url,
            venue=venue,
            source='Frontiers in Psychology'
        )

    def _search_plos_one(self, query: str, num_results: int) -> List[Paper]:
        url = "https://api.plos.org/search"
        params = {
            'q': query,
            'rows': num_results,
            'wt': 'json'
        }

        try:
            response = self.session.get(url, params=params, timeout=30)
            data = response.json()
            docs = data.get('response', {}).get('docs', [])

            papers = []
            for item in docs[:num_results]:
                try:
                    paper = self._parse_plos_result(item)
                    if paper:
                        papers.append(paper)
                except:
                    continue

            return papers
        except:
            return []

    def _parse_plos_result(self, item) -> Optional[Paper]:
        title = item.get('title_display', '')

        authors = item.get('author_display', [])
        if isinstance(authors, str):
            authors = [authors]

        year = 0
        pub_date = item.get('publication_date', '')
        year_match = re.search(r'\b(19|20)\d{2}\b', pub_date)
        if year_match:
            year = int(year_match.group())

        abstract = item.get('abstract', [])[0] if item.get('abstract') else ''

        url = f"https://journals.plos.org/plosone/article?id={item.get('id', '')}"

        pdf_url = f"https://journals.plos.org/plosone/article/file?id={item.get('id', '')}&type=printable"

        venue = 'PLOS ONE'

        return Paper(
            title=title,
            authors=authors,
            year=year,
            citation_count=0,
            abstract=abstract,
            url=url,
            pdf_url=pdf_url,
            venue=venue,
            source='PLOS ONE'
        )

    def _search_sage_management(self, query: str, num_results: int) -> List[Paper]:
        url = "https://journals.sagepub.com/search"
        params = {
            'q': query,
            'subject': 'Business & Management',
            'count': num_results
        }

        try:
            response = self.session.get(url, params=params, timeout=30)
            soup = BeautifulSoup(response.text, 'html.parser')
            results = soup.find_all('div', class_='item')

            papers = []
            for result in results[:num_results]:
                try:
                    paper = self._parse_sage_result(result)
                    if paper:
                        papers.append(paper)
                except:
                    continue

            return papers
        except:
            return []

    def _parse_sage_result(self, result) -> Optional[Paper]:
        title_elem = result.find('h3')
        if not title_elem:
            return None

        title = title_elem.get_text().strip()

        link = title_elem.find('a')
        url = link.get('href', '') if link else ''

        authors_elem = result.find('div', class_='authors')
        authors = []
        if authors_elem:
            authors = [a.strip() for a in authors_elem.get_text().split(',')]

        abstract_elem = result.find('div', class_='abstract')
        abstract = abstract_elem.get_text().strip() if abstract_elem else ''

        journal_elem = result.find('div', class_='journal')
        venue = journal_elem.get_text().strip() if journal_elem else ''

        year = 0
        year_match = re.search(r'\b(19|20)\d{2}\b', venue)
        if year_match:
            year = int(year_match.group())

        pdf_url = None

        return Paper(
            title=title,
            authors=authors,
            year=year,
            citation_count=0,
            abstract=abstract,
            url=url,
            pdf_url=pdf_url,
            venue=venue,
            source='SAGE Management'
        )

    def _search_emerald_management(self, query: str, num_results: int) -> List[Paper]:
        url = "https://www.emerald.com/insight/search"
        params = {
            'q': query,
            'p': 'management',
            'count': num_results
        }

        try:
            response = self.session.get(url, params=params, timeout=30)
            soup = BeautifulSoup(response.text, 'html.parser')
            results = soup.find_all('div', class_='search-result')

            papers = []
            for result in results[:num_results]:
                try:
                    paper = self._parse_emerald_result(result)
                    if paper:
                        papers.append(paper)
                except:
                    continue

            return papers
        except:
            return []

    def _parse_emerald_result(self, result) -> Optional[Paper]:
        title_elem = result.find('h3')
        if not title_elem:
            return None

        title = title_elem.get_text().strip()

        link = title_elem.find('a')
        url = link.get('href', '') if link else ''

        authors_elem = result.find('div', class_='authors')
        authors = []
        if authors_elem:
            authors = [a.strip() for a in authors_elem.get_text().split(',')]

        abstract_elem = result.find('div', class_='abstract')
        abstract = abstract_elem.get_text().strip() if abstract_elem else ''

        journal_elem = result.find('div', class_='journal')
        venue = journal_elem.get_text().strip() if journal_elem else ''

        year = 0
        year_match = re.search(r'\b(19|20)\d{2}\b', venue)
        if year_match:
            year = int(year_match.group())

        pdf_url = None

        return Paper(
            title=title,
            authors=authors,
            year=year,
            citation_count=0,
            abstract=abstract,
            url=url,
            pdf_url=pdf_url,
            venue=venue,
            source='Emerald Management'
        )

    def _search_tandf_management(self, query: str, num_results: int) -> List[Paper]:
        url = "https://www.tandfonline.com/action/doSearch"
        params = {
            'AllField': query,
            'SeriesKey': 'tman20',
            'pageSize': num_results
        }

        try:
            response = self.session.get(url, params=params, timeout=30)
            soup = BeautifulSoup(response.text, 'html.parser')
            results = soup.find_all('div', class_='search-result-item')

            papers = []
            for result in results[:num_results]:
                try:
                    paper = self._parse_tandf_result(result)
                    if paper:
                        papers.append(paper)
                except:
                    continue

            return papers
        except:
            return []

    def _parse_tandf_result(self, result) -> Optional[Paper]:
        title_elem = result.find('h3')
        if not title_elem:
            return None

        title = title_elem.get_text().strip()

        link = title_elem.find('a')
        url = link.get('href', '') if link else ''

        authors_elem = result.find('div', class_='authors')
        authors = []
        if authors_elem:
            authors = [a.strip() for a in authors_elem.get_text().split(',')]

        abstract_elem = result.find('div', class_='abstract')
        abstract = abstract_elem.get_text().strip() if abstract_elem else ''

        journal_elem = result.find('div', class_='journal')
        venue = journal_elem.get_text().strip() if journal_elem else ''

        year = 0
        year_match = re.search(r'\b(19|20)\d{2}\b', venue)
        if year_match:
            year = int(year_match.group())

        pdf_url = None

        return Paper(
            title=title,
            authors=authors,
            year=year,
            citation_count=0,
            abstract=abstract,
            url=url,
            pdf_url=pdf_url,
            venue=venue,
            source='Taylor & Francis Management'
        )

    def _search_wiley_management(self, query: str, num_results: int) -> List[Paper]:
        url = "https://onlinelibrary.wiley.com/action/doSearch"
        params = {
            'AllField': query,
            'SeriesKey': 'man',
            'pageSize': num_results
        }

        try:
            response = self.session.get(url, params=params, timeout=30)
            soup = BeautifulSoup(response.text, 'html.parser')
            results = soup.find_all('div', class_='item__body')

            papers = []
            for result in results[:num_results]:
                try:
                    paper = self._parse_wiley_result(result)
                    if paper:
                        papers.append(paper)
                except:
                    continue

            return papers
        except:
            return []

    def _parse_wiley_result(self, result) -> Optional[Paper]:
        title_elem = result.find('h3')
        if not title_elem:
            return None

        title = title_elem.get_text().strip()

        link = title_elem.find('a')
        url = link.get('href', '') if link else ''

        authors_elem = result.find('div', class_='authors')
        authors = []
        if authors_elem:
            authors = [a.strip() for a in authors_elem.get_text().split(',')]

        abstract_elem = result.find('div', class_='abstract')
        abstract = abstract_elem.get_text().strip() if abstract_elem else ''

        journal_elem = result.find('div', class_='journal')
        venue = journal_elem.get_text().strip() if journal_elem else ''

        year = 0
        year_match = re.search(r'\b(19|20)\d{2}\b', venue)
        if year_match:
            year = int(year_match.group())

        pdf_url = None

        return Paper(
            title=title,
            authors=authors,
            year=year,
            citation_count=0,
            abstract=abstract,
            url=url,
            pdf_url=pdf_url,
            venue=venue,
            source='Wiley Management'
        )

    def _parse_authors_info(self, authors_info: str):
        authors = []
        year = 0
        venue = ''

        try:
            year_match = re.search(r'\b(19|20)\d{2}\b', authors_info)
            if year_match:
                year = int(year_match.group())

            parts = authors_info.split('-')
            if len(parts) >= 2:
                authors_str = parts[0].strip()
                authors = [a.strip() for a in authors_str.split(',') if a.strip()]
                venue = parts[1].strip()
            else:
                authors_str = authors_info.strip()
                authors = [a.strip() for a in authors_str.split(',') if a.strip()]
        except Exception:
            pass

        return authors, year, venue

    def _parse_citation_count(self, citation_elem) -> int:
        citation_text = citation_elem.get_text()
        match = re.search(r'Cited by (\d+)', citation_text)
        if match:
            return int(match.group(1))
        return 0


def main():
    st.set_page_config(
        page_title="心理学与管理学论文搜索",
        page_icon="📚",
        layout="wide",
        initial_sidebar_state="expanded"
    )

    st.title("📚 心理学与管理学论文搜索工具")
    st.markdown("---")

    st.sidebar.title("⚙️ 搜索设置")

    query = st.text_input("🔍 搜索关键词", placeholder="输入中英文关键词，如：领导力心理学、organizational behavior")

    st.sidebar.subheader("📊 选择数据源")

    source_options = {
        'google_scholar': 'Google Scholar',
        'apa_psycnet': 'APA PsycNET (心理学权威)',
        'springer_psychology': 'Springer Psychology (心理学)',
        'frontiers_psychology': 'Frontiers in Psychology (心理学)',
        'plos_one': 'PLOS ONE (心理学)',
        'sage_management': 'SAGE Management (管理学)',
        'emerald_management': 'Emerald Management (管理学)',
        'tandf_management': 'Taylor & Francis Management (管理学)',
        'wiley_management': 'Wiley Management (管理学)'
    }

    selected_sources = st.sidebar.multiselect(
        "选择要搜索的数据源",
        list(source_options.values()),
        default=list(source_options.values())
    )

    source_map = {v: k for k, v in source_options.items()}
    selected_source_keys = [source_map[s] for s in selected_sources]

    st.sidebar.subheader("📈 结果数量")
    num_results = st.sidebar.slider("选择要获取的论文数量", min_value=5, max_value=50, value=10, step=5)

    st.sidebar.subheader("⏱️ 搜索延迟")
    delay_range = st.sidebar.slider("搜索延迟（秒）", min_value=1, max_value=10, value=(2, 5), step=1)

    col1, col2 = st.columns(2)
    with col1:
        search_button = st.button("🚀 开始搜索", type="primary", use_container_width=True)
    with col2:
        clear_button = st.button("🗑️ 清除结果", use_container_width=True)

    if 'papers' not in st.session_state:
        st.session_state.papers = []
        st.session_state.search_performed = False

    if clear_button:
        st.session_state.papers = []
        st.session_state.search_performed = False
        st.rerun()

    if search_button and query:
        if not selected_sources:
            st.error("⚠️ 请至少选择一个数据源")
        else:
            st.info(f"🔍 正在搜索: **{query}**")
            st.info(f"📊 从 {len(selected_sources)} 个数据源搜索 {num_results} 篇论文")

            progress_bar = st.progress(0)
            status_text = st.empty()

            def progress_callback(current, total, source):
                progress = current / total
                progress_bar.progress(progress)
                status_text.text(f"正在搜索 {source}... ({current}/{total})")

            searcher = PsychologyManagementSearcher(delay_range=delay_range)

            try:
                papers = searcher.search_papers(
                    query=query,
                    num_results=num_results,
                    sources=selected_source_keys,
                    progress_callback=progress_callback
                )

                progress_bar.progress(1.0)
                status_text.text("✅ 搜索完成！")

                st.session_state.papers = papers
                st.session_state.search_performed = True

                if papers:
                    st.success(f"🎉 成功找到 {len(papers)} 篇论文！")
                else:
                    st.warning("⚠️ 未找到相关论文，请尝试其他关键词或数据源")

            except Exception as e:
                st.error(f"❌ 搜索过程中出现错误: {str(e)}")
                st.info("💡 提示：某些数据源可能需要代理或订阅账号")

    if st.session_state.search_performed and st.session_state.papers:
        st.markdown("---")
        st.subheader("📋 搜索结果")

        tabs = st.tabs(["📄 论文列表", "📊 数据表格", "📥 下载"])

        with tabs[0]:
            for i, paper in enumerate(st.session_state.papers, 1):
                with st.expander(f"{i}. {paper.title} ({paper.year})", expanded=i == 1):
                    col1, col2 = st.columns([3, 1])
                    with col1:
                        st.write(f"**作者**: {', '.join(paper.authors)}")
                        st.write(f"**年份**: {paper.year}")
                        st.write(f"**引用数**: {paper.citation_count}")
                        st.write(f"**来源**: {paper.source}")
                        st.write(f"**期刊**: {paper.venue}")
                        st.write(f"**摘要**: {paper.abstract[:200]}..." if len(paper.abstract) > 200 else f"**摘要**: {paper.abstract}")
                    with col2:
                        if paper.url:
                            st.markdown(f"[🔗 论文链接]({paper.url})")
                        if paper.pdf_url:
                            st.markdown(f"[📥 PDF链接]({paper.pdf_url})")

        with tabs[1]:
            df_data = []
            for paper in st.session_state.papers:
                df_data.append({
                    '标题': paper.title,
                    '作者': '; '.join(paper.authors),
                    '年份': paper.year,
                    '引用数': paper.citation_count,
                    '来源': paper.source,
                    '期刊': paper.venue,
                    '论文链接': paper.url,
                    'PDF链接': paper.pdf_url or '',
                    '摘要': paper.abstract[:100] + '...' if len(paper.abstract) > 100 else paper.abstract
                })

            df = pd.DataFrame(df_data)
            st.dataframe(df, use_container_width=True, height=400)

        with tabs[2]:
            st.subheader("📥 下载搜索结果")

            csv_data = []
            for paper in st.session_state.papers:
                csv_data.append({
                    '标题': paper.title,
                    '作者': '; '.join(paper.authors),
                    '年份': paper.year,
                    '引用数': paper.citation_count,
                    '摘要': paper.abstract,
                    '论文链接': paper.url,
                    'PDF链接': paper.pdf_url or '',
                    '期刊/会议': paper.venue,
                    '来源': paper.source
                })

            csv_df = pd.DataFrame(csv_data)

            csv = csv_df.to_csv(index=False, encoding='utf-8-sig')
            st.download_button(
                label="📥 下载CSV文件",
                data=csv,
                file_name=f"{query}_papers.csv",
                mime="text/csv",
                use_container_width=True
            )

            json_data = json.dumps(csv_data, ensure_ascii=False, indent=2)
            st.download_button(
                label="📥 下载JSON文件",
                data=json_data,
                file_name=f"{query}_papers.json",
                mime="application/json",
                use_container_width=True
            )

    st.markdown("---")
    st.subheader("ℹ️ 使用说明")

    with st.expander("📖 详细说明"):
        st.markdown("""
        ### 支持的数据源

        **心理学领域：**
        - **Google Scholar**: 最全面的学术搜索引擎
        - **APA PsycNET**: 美国心理学会官方数据库（最权威）
        - **Springer Psychology**: Springer出版社的心理学期刊
        - **Frontiers in Psychology**: 开放获取心理学期刊（免费PDF）
        - **PLOS ONE**: 多学科开放获取期刊（免费PDF）

        **管理学领域：**
        - **SAGE Management**: SAGE出版社的管理学期刊（权威）
        - **Emerald Management**: Emerald出版社的管理学期刊（权威）
        - **Taylor & Francis Management**: Taylor & Francis出版社的管理学期刊
        - **Wiley Management**: Wiley出版社的管理学期刊（权威）

        ### 使用技巧

        1. **关键词搜索**: 支持中英文关键词，如"领导力心理学"、"organizational behavior"
        2. **多源搜索**: 建议选择多个数据源以获得更全面的结果
        3. **免费PDF**: Frontiers in Psychology 和 PLOS ONE 提供100%免费PDF
        4. **权威期刊**: APA PsycNET、SAGE、Emerald、Wiley 包含最权威的研究

        ### 注意事项

        - Google Scholar 在中国大陆可能需要代理
        - 某些期刊需要订阅才能访问全文
        - 搜索速度取决于选择的数据库数量
        - 建议使用较长的搜索延迟以避免被限制访问
        """)

    st.markdown("---")
    st.markdown("💡 **提示**: 本工具仅供学术研究使用，请遵守相关网站的使用条款")


if __name__ == "__main__":
    main()
