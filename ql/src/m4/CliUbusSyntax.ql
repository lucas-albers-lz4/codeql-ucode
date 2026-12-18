/**
 * @name CLI ubus call syntax inventory
 * @description Lists direct ubus.call and model.ubus.call source locations.
 * @tags testing
 */

import codeql.ucode.Concepts
import codeql.ucode.ast.internal.TreeSitter

private predicate nestedCall(UCODE::CallExpression call) {
  exists(UCODE::MemberExpression callee, UCODE::MemberExpression receiver |
    call.getFunction() = callee and
    callee.getObject() = receiver and
    receiver.getObject().(UCODE::Identifier).getValue() = "model" and
    receiver.getProperty().getValue() = "ubus" and
    callee.getProperty().getValue() = "call" and
    not exists(receiver.getOptionalChain()) and
    not exists(callee.getOptionalChain()) and
    not exists(call.getOptionalChain())
  )
}

from UCODE::CallExpression call, string receiver
where
  call instanceof UbusCall and receiver = "ubus"
  or
  nestedCall(call) and receiver = "model.ubus"
select call, call.getLocation().getFile().getRelativePath(),
  call.getLocation().getStartLine(), call.getLocation().getStartColumn(), receiver
