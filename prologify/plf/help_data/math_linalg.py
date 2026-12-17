DATA = {
    "category": "math.linalg",
    "title": "Linear Algebra",
    "description": "Exact rational matrix and vector operations using VDR arithmetic.",
    "entries": [
        {
            "name": "det",
            "title": "Determinant",
            "syntax": "Result = det(Matrix)",
            "description": "Compute the determinant of a square VDR matrix. Result is an exact rational scalar.",
            "args": [
                {"name": "Matrix", "type": "vdr_mat", "desc": "Square matrix."},
            ],
            "returns": {"type": "vdr", "desc": "Determinant value."},
            "examples": [
                {"input": "D = det(mat[[1,2],[3,4]])", "output": "(-2, 1)  (-2.0)"},
            ],
            "related": ["inv", "solve", "trace"],
        },
        {
            "name": "inv",
            "title": "Matrix Inverse",
            "syntax": "Result = inv(Matrix)",
            "description": "Compute the inverse of a square VDR matrix. The result is exact. Fails if the matrix is singular.",
            "args": [
                {"name": "Matrix", "type": "vdr_mat", "desc": "Square non-singular matrix."},
            ],
            "returns": {"type": "vdr_mat", "desc": "Inverse matrix."},
            "examples": [
                {"input": "I = inv(mat[[1,2],[3,4]])", "output": "mat[[-2, 1], [3/2, -1/2]]"},
            ],
            "related": ["det", "solve"],
        },
        {
            "name": "solve",
            "title": "Solve Linear System",
            "syntax": "Result = solve(Matrix, B)",
            "description": "Solve the linear system Ax = b for x. A is a square matrix, b is a column vector. The solution is exact.",
            "args": [
                {"name": "Matrix", "type": "vdr_mat", "desc": "Coefficient matrix A."},
                {"name": "B", "type": "vdr_vec", "desc": "Right-hand side vector b."},
            ],
            "returns": {"type": "vdr_vec", "desc": "Solution vector x."},
            "related": ["det", "inv"],
        },
        {
            "name": "dot",
            "title": "Dot Product",
            "syntax": "Result = dot(A, B)  or  Result = A . B",
            "description": "Compute the dot product of two VDR vectors. Both vectors must have the same dimension.",
            "args": [
                {"name": "A", "type": "vdr_vec", "desc": "First vector."},
                {"name": "B", "type": "vdr_vec", "desc": "Second vector."},
            ],
            "returns": {"type": "vdr", "desc": "Dot product scalar."},
            "examples": [
                {"input": "R = vec[1,2,3] . vec[4,5,6]", "output": "(32, 1)  (32.0)"},
            ],
            "related": ["norm_sq", "@"],
        },
        {
            "name": "norm_sq",
            "title": "Squared Norm",
            "syntax": "Result = norm_sq(V)",
            "description": "Compute the squared Euclidean norm of a VDR vector: V dot V. Stays exact without a square root.",
            "args": [
                {"name": "V", "type": "vdr_vec", "desc": "Vector."},
            ],
            "returns": {"type": "vdr", "desc": "Squared norm."},
            "related": ["dot", "||V||"],
            "notes": "Use ||V|| for the actual norm (involves sqrt). Use norm_sq to stay exact.",
        },
        {
            "name": "trace",
            "title": "Matrix Trace",
            "syntax": "Result = trace(Matrix)",
            "description": "Sum of the diagonal elements of a square matrix.",
            "args": [
                {"name": "Matrix", "type": "vdr_mat", "desc": "Square matrix."},
            ],
            "returns": {"type": "vdr", "desc": "Trace value."},
            "related": ["det"],
        },
        {
            "name": "rank",
            "title": "Matrix Rank",
            "syntax": "Result = rank(Matrix)",
            "description": "Compute the rank of a matrix via row reduction.",
            "args": [
                {"name": "Matrix", "type": "vdr_mat", "desc": "Matrix."},
            ],
            "returns": {"type": "int", "desc": "Rank."},
            "related": ["rref", "det"],
        },
        {
            "name": "rref",
            "title": "Reduced Row Echelon Form",
            "syntax": "Result = rref(Matrix)",
            "description": "Compute the reduced row echelon form of a matrix.",
            "args": [
                {"name": "Matrix", "type": "vdr_mat", "desc": "Matrix."},
            ],
            "returns": {"type": "vdr_mat", "desc": "RREF matrix."},
            "related": ["rank", "solve"],
        },
    ],
}
