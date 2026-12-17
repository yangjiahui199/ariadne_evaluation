# unit_test — Fprint 字节数修复 UT 结果

## 命令

```
env -u NO_COLOR TERM=xterm CLICOLOR_FORCE=1 go test -count=1 ./...
```

## 退出码

```
0
```

## 结果（原始输出）

```
ok  	github.com/fatih/color	0.004s
```

## 说明

- 全部测试通过，无失败用例。
- 覆盖 plan.json 要求的验收命令与新增 Fprint 用例（成功字节数、禁用仅正文、错误即停与 err/n 一致）。
- 本轮 scope 仅 review 与 UT；未执行编译、部署、功能测试（plan 未规定覆盖率阈值，未伪造覆盖率数字）。
