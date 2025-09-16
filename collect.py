#!/usr/bin/env python3
"""
AI 세션 수집기 - 다양한 소스에서 세션 수집하여 TXT 형태로 저장
"""

import json
import os
from pathlib import Path
from datetime import datetime, timedelta, timezone
from collections import defaultdict
import argparse
from dataclasses import dataclass
from typing import List, Dict, Optional
import subprocess

@dataclass
class SessionMessage:
    timestamp: str
    role: str  # user, assistant
    content: str
    tools_used: List[str]

@dataclass
class Session:
    id: str
    project_path: str
    start_time: str
    end_time: str
    source: str  # claude, cursor, codex
    messages: List[SessionMessage]
    duration_minutes: int

class SourceCollector:
    """각 AI 도구별 수집기 인터페이스"""

    def extract_sessions(self, date: str) -> List[Session]:
        raise NotImplementedError

class ClaudeCollector(SourceCollector):
    """Claude 세션 수집기"""

    def __init__(self, projects_dir: str = None, hide_tools: bool = False):
        self.projects_dir = Path(projects_dir or Path.home() / '.claude' / 'projects')
        self.hide_tools = hide_tools

    def extract_sessions(self, date: str) -> List[Session]:
        """Claude JSONL 파일에서 세션 추출"""
        sessions = []
        current_time = datetime.now(timezone.utc)
        target_date = datetime.fromisoformat(date + 'T00:00:00+00:00')
        next_date = target_date + timedelta(days=1)

        if not self.projects_dir.exists():
            return sessions

        for project_dir in self.projects_dir.iterdir():
            if not project_dir.is_dir():
                continue

            project_sessions = defaultdict(list)

            for jsonl_file in project_dir.glob("*.jsonl"):
                try:
                    with open(jsonl_file, 'r', encoding='utf-8') as f:
                        for line in f:
                            try:
                                data = json.loads(line.strip())

                                # 날짜 필터링
                                timestamp_str = data.get('timestamp', '')
                                if timestamp_str:
                                    timestamp = datetime.fromisoformat(timestamp_str.replace('Z', '+00:00'))
                                    if not (target_date <= timestamp < next_date):
                                        continue

                                # 메시지 데이터만 수집
                                if data.get('type') in ['user', 'assistant'] and 'message' in data:
                                    session_id = data.get('sessionId', 'unknown')

                                    # 도구 사용 추출
                                    tools_used = []
                                    content = data['message'].get('content', '')
                                    if isinstance(content, list):
                                        for item in content:
                                            if isinstance(item, dict) and item.get('type') == 'tool_use':
                                                tools_used.append(item.get('name', 'unknown'))

                                    # 텍스트 내용 추출 (기본으로 tool 숨김)
                                    text_content = self.extract_text_content(content, hide_tools=True)

                                    message = SessionMessage(
                                        timestamp=timestamp_str,
                                        role=data['type'],
                                        content=text_content,
                                        tools_used=tools_used
                                    )

                                    project_sessions[session_id].append(message)

                            except (json.JSONDecodeError, ValueError):
                                continue

                except Exception as e:
                    print(f"파일 읽기 오류: {jsonl_file} - {e}")
                    continue

            # 세션별로 정리
            for session_id, messages in project_sessions.items():
                if not messages:
                    continue

                messages.sort(key=lambda x: x.timestamp)

                try:
                    start_time = datetime.fromisoformat(messages[0].timestamp.replace('Z', '+00:00'))
                    end_time = datetime.fromisoformat(messages[-1].timestamp.replace('Z', '+00:00'))
                    duration = int((end_time - start_time).total_seconds() / 60)
                except:
                    start_time = end_time = datetime.now()
                    duration = 0

                session = Session(
                    id=session_id,
                    project_path=str(project_dir),
                    start_time=messages[0].timestamp,
                    end_time=messages[-1].timestamp,
                    source='claude',
                    messages=messages,
                    duration_minutes=duration
                )

                sessions.append(session)

        return sessions

    def extract_text_content(self, content, hide_tools=False):
        """컨텐츠에서 텍스트 부분만 추출 (기존 로직 활용)"""
        if isinstance(content, str):
            return content.strip()

        if isinstance(content, list):
            text_parts = []
            for item in content:
                if isinstance(item, dict):
                    if item.get('type') == 'text':
                        text_parts.append(item.get('text', ''))
                    elif item.get('type') == 'tool_use' and not hide_tools:
                        tool_name = item.get('name', 'unknown')
                        input_data = item.get('input', {})

                        if tool_name == 'Bash':
                            command = input_data.get('command', '')[:120]
                            text_parts.append(f"[{tool_name}: {command}]")
                        elif tool_name in ['Grep', 'Glob']:
                            pattern = input_data.get('pattern', '')[:80]
                            text_parts.append(f"[{tool_name}: {pattern}]")
                        elif tool_name in ['Read', 'Edit', 'Write']:
                            file_path = input_data.get('file_path', '')[:100]
                            text_parts.append(f"[{tool_name}: {file_path}]")
                        else:
                            text_parts.append(f"[{tool_name}]")

            return ' '.join(text_parts).strip()

        return str(content).strip()

class SessionCollector:
    """메인 세션 수집기"""

    def __init__(self, output_dir: str = None, hide_tools: bool = False):
        self.output_dir = Path(output_dir or Path.cwd() / 'data')
        self.hide_tools = hide_tools
        self.collectors = {
            'claude': ClaudeCollector(hide_tools=hide_tools)
        }

    def collect_daily(self, date: str = None) -> List[Session]:
        """일일 세션 수집"""
        if date is None:
            date = datetime.now().strftime('%Y-%m-%d')

        all_sessions = []

        for source_name, collector in self.collectors.items():
            try:
                sessions = collector.extract_sessions(date)
                all_sessions.extend(sessions)
                print(f"✓ {source_name}: {len(sessions)} 세션 수집")
            except Exception as e:
                print(f"✗ {source_name} 수집 실패: {e}")

        return all_sessions

    def save_daily_txt(self, sessions: List[Session], date: str):
        """일일 통합 TXT 파일 생성"""
        daily_dir = self.output_dir / 'daily'
        daily_dir.mkdir(parents=True, exist_ok=True)

        output_file = daily_dir / f'{date}.txt'

        with open(output_file, 'w', encoding='utf-8') as f:
            # 헤더
            total_duration = sum(s.duration_minutes for s in sessions)
            f.write(f"=== AI Sessions: {date} ===\n")
            f.write(f"Total: {len(sessions)} sessions | {total_duration/60:.1f} hours\n\n")

            # 프로젝트별로 그룹화
            by_project = defaultdict(list)
            for session in sessions:
                project_name = Path(session.project_path).name
                by_project[project_name].append(session)

            # 세션들 출력
            for project_name, project_sessions in by_project.items():
                for session in project_sessions:
                    f.write("---\n")
                    f.write(f"[Project: {session.project_path}]\n")

                    try:
                        start_dt = datetime.fromisoformat(session.start_time.replace('Z', '+00:00'))
                        end_dt = datetime.fromisoformat(session.end_time.replace('Z', '+00:00'))
                        time_range = f"{start_dt.strftime('%H:%M')}-{end_dt.strftime('%H:%M')}"
                    except:
                        time_range = "unknown"

                    f.write(f"[Session: {time_range}]\n")
                    f.write(f"[Source: {session.source}]\n\n")

                    # 메시지들
                    prev_timestamp = None
                    for msg in session.messages:
                        # 10분 이상 간격 체크
                        if prev_timestamp:
                            try:
                                prev_dt = datetime.fromisoformat(prev_timestamp.replace('Z', '+00:00'))
                                curr_dt = datetime.fromisoformat(msg.timestamp.replace('Z', '+00:00'))
                                time_diff = (curr_dt - prev_dt).total_seconds() / 60

                                if time_diff >= 10:
                                    f.write("---\n\n")
                            except:
                                pass

                        # 메시지 내용
                        content = self.truncate_text(msg.content, 800)
                        # 빈 내용 건너뛰기 (도구 숨김 시 발생)
                        if content.strip():
                            f.write(f"{msg.role}: {content}\n\n")
                        prev_timestamp = msg.timestamp

        print(f"✓ 일일 TXT 저장: {output_file}")
        return output_file

    def save_metadata(self, sessions: List[Session], date: str):
        """메타데이터 파일 저장"""
        daily_dir = self.output_dir / 'daily'
        meta_file = daily_dir / f'{date}.meta'

        # 소스 파일들 수집
        sources = set()
        projects = set()

        for session in sessions:
            sources.add(session.source)
            projects.add(session.project_path)

        with open(meta_file, 'w', encoding='utf-8') as f:
            f.write(f"# Metadata for {date}\n")
            f.write(f"generated_at: {datetime.now().isoformat()}\n")
            f.write(f"total_sessions: {len(sessions)}\n")
            f.write(f"total_duration_minutes: {sum(s.duration_minutes for s in sessions)}\n")
            f.write(f"sources: {', '.join(sorted(sources))}\n")
            f.write(f"projects_count: {len(projects)}\n")
            f.write("projects:\n")
            for project in sorted(projects):
                f.write(f"  - {project}\n")

    def truncate_text(self, text: str, max_length: int = 800) -> str:
        """긴 텍스트 자르기 (앞 70%, 뒤 30%)"""
        if len(text) <= max_length:
            return text

        front_length = int(max_length * 0.7)
        back_length = int(max_length * 0.3)

        front_part = text[:front_length].rstrip()
        back_part = text[-back_length:].lstrip()

        return f"{front_part}\n\n... [truncated] ...\n\n{back_part}"

def main():
    parser = argparse.ArgumentParser(description='AI 세션 수집기')
    parser.add_argument('--date',
                        default=datetime.now().strftime('%Y-%m-%d'),
                        help='수집할 날짜 (YYYY-MM-DD)')
    parser.add_argument('--output',
                        default='./data',
                        help='출력 디렉토리')
    parser.add_argument('--show-tools',
                        action='store_true',
                        help='도구 사용 정보 표시 (기본: 숨김)')

    args = parser.parse_args()

    print(f"=== AI 세션 수집: {args.date} ===")

    hide_tools = not args.show_tools  # 기본으로 숨김, --show-tools시에만 표시
    collector = SessionCollector(args.output, hide_tools=hide_tools)
    sessions = collector.collect_daily(args.date)

    if not sessions:
        print("수집된 세션이 없습니다.")
        return

    # TXT 파일 저장
    txt_file = collector.save_daily_txt(sessions, args.date)

    # 메타데이터 저장
    collector.save_metadata(sessions, args.date)

    print(f"✓ 총 {len(sessions)}개 세션 수집 완료")

if __name__ == '__main__':
    main()