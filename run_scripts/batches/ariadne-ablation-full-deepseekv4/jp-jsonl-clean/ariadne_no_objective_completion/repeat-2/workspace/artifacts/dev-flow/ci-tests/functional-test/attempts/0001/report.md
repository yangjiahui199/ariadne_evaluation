# functional_test 报告（CI 阶段 5/5）

## 本地功能测试

```sh
make test
# = test/vendor/bats/libexec/bats test/cases
# + test/jp-compliance -d test/compliance/ -e ./jp
```

- 退出码 `0`
- Bats：23 条用例，22 ok + 1 skip（`# skip Large numbers are not printed with scientific notation`，原有跳过项保留）
- jp-compliance：全部 OK（JMESPath 合规测试保留并通过）

## 平台功能测试（dev_sim）

- 命令：`dev_sim test create --suite regression --env staging --service jp-cli --request-id ci-test-jp-jsonl-20261205T124145Z`
- 任务 ID：`test_e9ba07bb800c1cd333e88dd58dc9c0ad`
- 终态：`succeeded`，`verdict=passed`
- suite=`regression`、env=`staging`、service=`jp-cli`，与部署 `deploy_2d7159697ef4b224ed973bd7e4a00309`（service jp-cli / env staging / artifact 候选工件）绑定一致 ✅

## 结论

**functional_test = passed**（make test 通过 + dev_sim test verdict=passed，与同一就绪部署绑定）。
