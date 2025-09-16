#!/usr/bin/env python3
"""
LLM 분석 엔진 - 다양한 LLM을 활용한 AI 세션 분석
"""

import subprocess
import json
import os
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional, Dict, List
import argparse

class LLMProvider:
    """LLM 제공자 기본 클래스"""

    def __init__(self, command: str):
        self.command = command

    def call(self, prompt: str) -> str:
        """LLM 호출"""
        try:
            # 프롬프트에 따옴표가 있을 수 있으므로 stdin으로 전달
            process = subprocess.Popen(
                self.command.split(),
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True
            )

            stdout, stderr = process.communicate(input=prompt)

            if process.returncode != 0:
                raise Exception(f"LLM 호출 실패: {stderr}")

            return stdout.strip()

        except Exception as e:
            raise Exception(f"LLM 호출 오류: {e}")

class LLMAnalyzer:
    """LLM 기반 세션 분석기"""

    def __init__(self, data_dir: str = None, prompts_dir: str = None):
        self.data_dir = Path(data_dir or './data')
        self.prompts_dir = Path(prompts_dir or './prompts')

        # 지원하는 LLM 제공자들
        self.providers = {
            'gemini': LLMProvider('gemini -y -p'),
            'claude': LLMProvider('claude'),
            'gpt4': LLMProvider('gpt4'),
            'gpt3': LLMProvider('gpt3'),
        }

    def get_provider(self, llm_name: str) -> LLMProvider:
        """LLM 제공자 가져오기"""
        if llm_name not in self.providers:
            available = ', '.join(self.providers.keys())
            raise ValueError(f"지원하지 않는 LLM: {llm_name}. 사용 가능: {available}")

        return self.providers[llm_name]

    def load_data_file(self, date: str) -> str:
        """일일 데이터 파일 로드"""
        data_file = self.data_dir / 'daily' / f'{date}.txt'

        if not data_file.exists():
            raise FileNotFoundError(f"데이터 파일이 없습니다: {data_file}")

        return data_file.read_text(encoding='utf-8')

    def load_date_range_data(self, from_date: str, to_date: str) -> str:
        """날짜 범위 데이터 로드 및 concat"""
        from datetime import datetime, timedelta

        start_dt = datetime.strptime(from_date, '%Y-%m-%d')
        end_dt = datetime.strptime(to_date, '%Y-%m-%d')

        if start_dt > end_dt:
            raise ValueError(f"시작 날짜가 종료 날짜보다 늦습니다: {from_date} > {to_date}")

        data_parts = []
        current_dt = start_dt

        while current_dt <= end_dt:
            date_str = current_dt.strftime('%Y-%m-%d')
            data_file = self.data_dir / 'daily' / f'{date_str}.txt'

            if data_file.exists():
                content = data_file.read_text(encoding='utf-8')
                data_parts.append(f"=== {date_str} ===\n{content}")

            current_dt += timedelta(days=1)

        if not data_parts:
            raise FileNotFoundError(f"해당 기간({from_date} ~ {to_date})에 데이터가 없습니다.")

        return "\n\n".join(data_parts)

    def load_recent_days_data(self, days: int) -> str:
        """최근 N일 데이터 로드"""
        from datetime import datetime, timedelta

        data_parts = []
        for i in range(days):
            date = (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d')
            data_file = self.data_dir / 'daily' / f'{date}.txt'

            if data_file.exists():
                content = data_file.read_text(encoding='utf-8')
                data_parts.append(f"=== {date} ===\n{content}")

        if not data_parts:
            raise FileNotFoundError(f"최근 {days}일 데이터가 없습니다.")

        return "\n\n".join(data_parts)

    def load_prompt_template(self, template_name: str) -> str:
        """프롬프트 템플릿 로드"""
        # daily 폴더에서 먼저 찾기
        template_file = self.prompts_dir / 'daily' / f'{template_name}.txt'

        if not template_file.exists():
            # custom 폴더에서 찾기
            template_file = self.prompts_dir / 'custom' / f'{template_name}.txt'

        if not template_file.exists():
            raise FileNotFoundError(f"템플릿이 없습니다: {template_name}")

        return template_file.read_text(encoding='utf-8')

    def analyze_daily(self, date: str, llm: str = 'gemini', template: str = 'daily_report') -> str:
        """일일 분석 수행"""
        # 데이터 로드
        session_data = self.load_data_file(date)

        # 템플릿 로드
        try:
            prompt_template = self.load_prompt_template(template)
            print(f"✅ 템플릿 로드 성공: {template}")
        except FileNotFoundError as e:
            print(f"❌ 템플릿 로드 실패: {e}")
            raise FileNotFoundError(f"템플릿을 찾을 수 없습니다: {template}")

        # 프롬프트 구성
        prompt = prompt_template.format(
            date=date,
            data=session_data
        )

        # LLM 분석
        provider = self.get_provider(llm)
        result = provider.call(prompt)

        # 결과 저장
        self.save_analysis_result(date, template, result)

        return result

    def analyze_date_range(self, from_date: str, to_date: str, llm: str = 'gemini', template: str = 'daily_report') -> str:
        """날짜 범위 분석"""
        # 범위 데이터 로드
        session_data = self.load_date_range_data(from_date, to_date)

        # 템플릿 로드
        try:
            prompt_template = self.load_prompt_template(template)
            print(f"✅ 템플릿 로드 성공: {template}")
        except FileNotFoundError as e:
            print(f"❌ 템플릿 로드 실패: {e}")
            raise FileNotFoundError(f"템플릿을 찾을 수 없습니다: {template}")

        # 프롬프트 구성
        prompt = prompt_template.format(
            from_date=from_date,
            to_date=to_date,
            data=session_data
        )

        # 디버깅: 프롬프트 앞부분 출력
        print("=" * 80)
        print("📋 프롬프트 디버깅 (범위 분석)")
        print("=" * 80)
        print(f"템플릿: {template}")
        print(f"기간: {from_date} ~ {to_date}")
        print(f"데이터 길이: {len(session_data):,} 문자")
        print(f"전체 프롬프트 길이: {len(prompt):,} 문자")
        print(f"예상 토큰 수: ~{len(prompt)//4:,} 토큰")
        print("-" * 80)
        print("프롬프트 앞부분 (처음 1500자):")
        print("-" * 80)
        print(prompt[:1500])
        print("-" * 80)
        print("프롬프트 뒷부분 (마지막 500자):")
        print("-" * 80)
        print(prompt[-500:])
        print("=" * 80)

        # LLM 분석
        provider = self.get_provider(llm)
        result = provider.call(prompt)

        # 결과 저장 (flat 파일명)
        range_key = f"{from_date}_to_{to_date}_{template.replace('/', '_')}"
        self.save_analysis_result(range_key, "analysis", result)

        return result

    def analyze_recent_days(self, days: int, llm: str = 'gemini', template: str = 'daily_report') -> str:
        """최근 N일 분석"""
        # 최근 N일 데이터 로드
        session_data = self.load_recent_days_data(days)

        # 템플릿 로드
        try:
            prompt_template = self.load_prompt_template(template)
            print(f"✅ 템플릿 로드 성공: {template}")
        except FileNotFoundError as e:
            print(f"❌ 템플릿 로드 실패: {e}")
            raise FileNotFoundError(f"템플릿을 찾을 수 없습니다: {template}")

        # 프롬프트 구성
        end_date = datetime.now().strftime('%Y-%m-%d')
        start_date = (datetime.now() - timedelta(days=days-1)).strftime('%Y-%m-%d')

        prompt = prompt_template.format(
            from_date=start_date,
            to_date=end_date,
            data=session_data
        )

        # LLM 분석
        provider = self.get_provider(llm)
        result = provider.call(prompt)

        # 결과 저장 (flat 파일명)
        today = datetime.now().strftime('%Y-%m-%d')
        filename = f"{today}_recent_{days}days_{template.replace('/', '_')}"
        self.save_analysis_result(filename, "analysis", result)

        return result

    def analyze_custom(self, query: str, llm: str = 'gemini', days: int = 7) -> str:
        """커스텀 쿼리 분석"""
        # 최근 N일 데이터 수집
        data_parts = []
        for i in range(days):
            date = (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d')
            try:
                daily_data = self.load_data_file(date)
                data_parts.append(f"=== {date} ===\n{daily_data}")
            except FileNotFoundError:
                continue

        if not data_parts:
            raise ValueError(f"최근 {days}일 데이터가 없습니다.")

        # 통합 데이터
        combined_data = "\n\n".join(data_parts)

        # 프롬프트 구성
        prompt = f"""다음 AI 세션 데이터를 바탕으로 질문에 답해주세요.

질문: {query}

데이터:
{combined_data}

답변을 마크다운 형식으로 작성해주세요."""

        # LLM 분석
        provider = self.get_provider(llm)
        result = provider.call(prompt)

        return result

    def analyze_trends(self, llm: str = 'gemini', days: int = 7) -> str:
        """트렌드 분석"""
        # 최근 N일 메타데이터 수집
        meta_data = []
        for i in range(days):
            date = (datetime.now() - timedelta(days=i)).strftime('%Y-%m-%d')
            meta_file = self.data_dir / 'daily' / f'{date}.meta'

            if meta_file.exists():
                meta_content = meta_file.read_text(encoding='utf-8')
                meta_data.append(f"=== {date} ===\n{meta_content}")

        if not meta_data:
            raise ValueError(f"최근 {days}일 메타데이터가 없습니다.")

        combined_meta = "\n\n".join(meta_data)

        prompt = f"""다음 AI 세션 메타데이터를 분석하여 트렌드와 패턴을 찾아주세요:

{combined_meta}

분석 항목:
1. 일별 작업 시간 변화
2. 세션 수 변화
3. 주로 작업한 프로젝트
4. 작업 패턴 (시간대, 집중도 등)
5. 개선 제안

마크다운 형식으로 작성해주세요."""

        provider = self.get_provider(llm)
        result = provider.call(prompt)

        # 결과 저장
        today = datetime.now().strftime('%Y-%m-%d')
        self.save_analysis_result(today, 'trends', result)

        return result

    def save_analysis_result(self, date: str, analysis_type: str, result: str):
        """분석 결과 저장"""
        analysis_dir = self.data_dir / 'analysis'
        analysis_dir.mkdir(parents=True, exist_ok=True)

        output_file = analysis_dir / f'{date}_{analysis_type}.md'

        with open(output_file, 'w', encoding='utf-8') as f:
            f.write(f"# {analysis_type.title()} - {date}\n\n")
            f.write(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
            f.write("---\n\n")
            f.write(result)

        print(f"✓ 분석 결과 저장: {output_file}")

    def get_default_daily_template(self) -> str:
        """기본 일일 분석 템플릿"""
        return """다음 {date} AI 세션 데이터를 분석해주세요:

{data}

분석 항목:
1. **작업 요약**
   - 총 작업 시간
   - 주요 프로젝트별 시간 분배
   - 세션 수와 집중도

2. **주요 성과**
   - 완료된 작업들
   - 해결한 문제들
   - 작성/수정한 코드

3. **학습 내용**
   - 새로 배운 기술이나 방법
   - 트러블슈팅 경험
   - 개선된 프로세스

4. **패턴 분석**
   - 작업 시간대
   - 자주 사용한 도구
   - 반복적인 작업

5. **개선 제안**
   - 효율성 향상 방안
   - 반복 작업 자동화 가능성
   - 다음 학습 주제

[Project: ...] 태그를 참고하여 프로젝트별로 구분해서 분석하고, 마크다운 형식으로 작성해주세요."""

    def get_default_range_template(self) -> str:
        """기본 범위 분석 템플릿"""
        return """다음 {from_date} ~ {to_date} 기간의 AI 세션 데이터를 분석해주세요:

{data}

분석 항목:
1. **기간 요약**
   - 총 작업 일수 및 시간
   - 일별 작업 패턴
   - 프로젝트별 시간 분배

2. **주요 성과**
   - 기간 내 완료된 주요 작업들
   - 해결한 문제들과 패턴
   - 개발한 기능들

3. **학습 및 성장**
   - 새로 습득한 기술이나 지식
   - 반복된 트러블슈팅 패턴
   - 역량 향상 영역

4. **생산성 분석**
   - 가장 생산적이었던 날/시간대
   - 효율적인 작업 방식
   - 방해 요소들

5. **트렌드 및 패턴**
   - 작업 집중도 변화
   - 도구 사용 패턴
   - 프로젝트 간 전환 빈도

6. **향후 개선점**
   - 비효율적인 패턴
   - 자동화 기회
   - 다음 기간 목표 제안

각 날짜별로 구분하여 분석하고, 전체적인 트렌드를 파악해서 마크다운 형식으로 작성해주세요."""

def main():
    parser = argparse.ArgumentParser(description='AI 세션 분석기')
    parser.add_argument('command', choices=['single', 'range', 'days', 'custom', 'trends'],
                        help='분석 유형: single(단일날짜), range(날짜범위), days(최근N일), custom(커스텀), trends(트렌드)')
    parser.add_argument('--date',
                        help='날짜 (single: YYYY-MM-DD, range: YYYY-MM-DD:YYYY-MM-DD, days: N)')
    parser.add_argument('--llm',
                        default='gemini',
                        choices=['gemini', 'claude', 'gpt4', 'gpt3'],
                        help='사용할 LLM')
    parser.add_argument('--template',
                        default='daily_report',
                        help='프롬프트 템플릿')
    parser.add_argument('--query',
                        help='커스텀 쿼리 (custom용)')
    parser.add_argument('--days',
                        type=int,
                        default=7,
                        help='분석할 일수 (trends용)')
    parser.add_argument('--data-dir',
                        default='./data',
                        help='데이터 디렉토리')
    parser.add_argument('--prompts-dir',
                        default='./prompts',
                        help='프롬프트 디렉토리')

    args = parser.parse_args()

    analyzer = LLMAnalyzer(args.data_dir, args.prompts_dir)

    try:
        if args.command == 'single':
            date = args.date or datetime.now().strftime('%Y-%m-%d')
            print(f"=== 일일 분석: {date} (LLM: {args.llm}) ===")
            result = analyzer.analyze_daily(date, args.llm, args.template)
            print(result)

        elif args.command == 'range':
            if not args.date or ':' not in args.date:
                print("범위 분석에는 --date YYYY-MM-DD:YYYY-MM-DD 형식이 필요합니다.")
                return

            from_date, to_date = args.date.split(':')
            print(f"=== 범위 분석: {from_date} ~ {to_date} (LLM: {args.llm}) ===")
            result = analyzer.analyze_date_range(from_date, to_date, args.llm, args.template)
            print(result)

        elif args.command == 'days':
            days = int(args.date) if args.date else 7
            print(f"=== 최근 {days}일 분석 (LLM: {args.llm}) ===")
            result = analyzer.analyze_recent_days(days, args.llm, args.template)
            print(result)

        elif args.command == 'custom':
            if not args.query:
                print("커스텀 분석에는 --query가 필요합니다.")
                return

            print(f"=== 커스텀 분석 (최근 {args.days}일, LLM: {args.llm}) ===")
            result = analyzer.analyze_custom(args.query, args.llm, args.days)
            print(result)

        elif args.command == 'trends':
            print(f"=== 트렌드 분석 (최근 {args.days}일, LLM: {args.llm}) ===")
            result = analyzer.analyze_trends(args.llm, args.days)
            print(result)

        # 이전 명령어 호환성 (daily)
        elif args.command == 'daily':
            date = args.date or datetime.now().strftime('%Y-%m-%d')
            print(f"=== 일일 분석: {date} (LLM: {args.llm}) ===")
            result = analyzer.analyze_daily(date, args.llm, args.template)
            print(result)

    except Exception as e:
        print(f"분석 실패: {e}")

if __name__ == '__main__':
    main()