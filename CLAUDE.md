# CarryDeck

## 브랜치와 버전

- 평소 변경 사항은 `develop`에서 작업합니다. 기능이나 수정 커밋에서는 `VERSION`을 바꾸거나 태그를 붙이지 않습니다.
- `main`에는 배포한 커밋만 둡니다. 직접 커밋하거나 squash, 병합 커밋을 만들지 않고 배포 시에만 `develop`까지 fast-forward합니다.
- 배포 태그는 `v0.1.0` 형식의 주석 태그입니다. 개발판의 `0.1.0+3`은 태그 이후 커밋이 3개라는 뜻입니다. 이 값은 빌드할 때 계산합니다.

## 배포

사용자가 해당 버전 배포를 요청했을 때만 깨끗한 `develop`에서 `./scripts/release.sh 0.1.1`과 같이 실행합니다. 스크립트가 테스트 후 버전 커밋을 만들고 `develop`, `main`, 주석 태그를 함께 푸시합니다. 설치 파일은 해당 태그에서 다시 빌드해 GitHub Releases에 올립니다. Windows용은 맥에서 `./scripts/build-windows.sh`로 만들며, 동작 확인은 사용자가 Windows PC에서 합니다. 자세한 절차는 README를 따릅니다.
