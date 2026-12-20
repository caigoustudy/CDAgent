# Java 生态与 JVM OOM / Arthas 排障手册

## 1. JVM 常见 OOM 类型与定位路径

### Java heap space
- **常见诱因**：大对象批量查询未分页、内存泄漏（静态集合持续引用、ThreadLocal 未 `remove`）、堆内存配置过小。
- **必备启动参数**：
  ```bash
  -Xms2g -Xmx2g -XX:+HeapDumpOnOutOfMemoryError -XX:HeapDumpPath=/var/log/app/heapdump.hprof
  ```
- **只读诊断命令**：
  ```bash
  jstat -gcutil <pid> 1000 10
  jmap -histo:live <pid> | head -n 30
  ```

### Metaspace OOM
- **常见诱因**：动态代理/反射/CGLIB 频繁生成类且无法卸载、Groovy 脚本未缓存。
- **建议参数**：`-XX:MetaspaceSize=256m -XX:MaxMetaspaceSize=512m`。

## 2. Arthas 高频只读排查命令

```bash
# 查看 CPU 占比最高的 5 个线程堆栈
thread -n 5

# 检测死锁
thread -b

# 追踪慢接口内部耗时（超过 200ms 才打印）
trace com.example.OrderService createOrder '#cost > 200'

# 观察方法入参、返回值与异常（不修改线上代码）
watch com.example.OrderService createOrder '{params, returnObj, throwExp}' -x 2 -n 5
```

## 3. HikariCP 连接池耗尽排查

当出现 `HikariPool-1 - Connection is not available, request timed out`：
1. 检查是否存在长事务或在 `@Transactional` 内部调用外部 HTTP/RPC 接口。
2. 检查慢 SQL 导致的连接长时间占用。
3. 核对 `maximum-pool-size`（通常并非越大越好，推荐公式 `connections = (core_count * 2) + effective_spindle_count`）与 `leak-detection-threshold`（如 `60000` ms 用于发现连接泄漏）。
