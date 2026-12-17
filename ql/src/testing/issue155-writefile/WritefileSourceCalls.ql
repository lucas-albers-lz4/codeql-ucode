/**
 * @name Source-declared fs.writefile calls
 * @description Lists direct imported writefile calls with the selected two-argument syntax.
 * @tags testing
 */

import codeql.ucode.m3.Models

from SourceDeclaredFsWritefileCall call
select call, call.getPathArgument()
